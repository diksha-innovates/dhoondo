"""Dhoondo: the service layer that ties storage, import, topics, AI and
search together. main.py (the HTTP layer) should stay a thin wrapper
around this class so the logic here is testable without a server.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

from app.ai import AIClient
from app.config import Settings
from app.importers import SAVED, SOURCES, REPOSTED, ImportErrorForUser, parse_reel_url, parse_upload
from app.models import Reel
from app.search import SearchEngine, run_search
from app.store import ReelStore, SQLiteReelStore
from app.topics import TOPIC_EMOJI, detect_topics

DEMO_WORKSPACE = "demo"
_WORKSPACE_RE = re.compile(r"^[A-Za-z0-9-]{8,64}$")


def is_valid_workspace(workspace_id: str) -> bool:
    return workspace_id == DEMO_WORKSPACE or bool(_WORKSPACE_RE.match(workspace_id or ""))


class NotAllowed(PermissionError):
    """Raised when an action isn't allowed for this workspace (e.g. demo)."""


class NotFound(LookupError):
    """Raised when a reel id doesn't exist in this workspace."""


class Dhoondo:
    def __init__(self, settings: Settings, store: Optional[ReelStore] = None):
        self.settings = settings
        self.store: ReelStore = store or SQLiteReelStore(settings.database_path)
        self.ai = AIClient(settings)
        self.search_engine = SearchEngine()

    # ---------------------------------------------------------------- demo

    def seed_demo(self) -> int:
        """Load the bundled sample library into the read-only demo workspace.

        Safe to call on every startup: it's a no-op once the demo
        workspace already has reels.
        """
        if self.store.count(DEMO_WORKSPACE) > 0:
            return 0
        demo_path = Path(__file__).parent / "demo_data.json"
        with open(demo_path, encoding="utf-8") as f:
            rows = json.load(f)
        reels = []
        for row in rows:
            parsed = parse_reel_url(row["url"])
            canonical, shortcode = parsed if parsed else (row["url"], row["url"])
            reels.append(
                Reel(
                    url=canonical,
                    shortcode=shortcode,
                    creator=row.get("creator", ""),
                    caption=row.get("caption", ""),
                    collection=row.get("collection", ""),
                    saved_at=row.get("saved_at"),
                    sources=list(row.get("sources", ["saved"])),
                )
            )
        self._understand(reels)
        added, _skipped = self.store.add_many(DEMO_WORKSPACE, reels)
        return added

    # ----------------------------------------------------------- internal

    def _understand(self, reels: list[Reel]) -> None:
        """Offline topic-tag any reel that doesn't already have topics."""
        for r in reels:
            if not r.topics:
                r.topics = detect_topics(r.search_text())

    def _writable(self, workspace_id: str) -> None:
        if workspace_id == DEMO_WORKSPACE:
            raise NotAllowed("The demo library is read-only. Start your own library to add reels.")

    def _room_for(self, workspace_id: str, n: int) -> None:
        current = self.store.count(workspace_id)
        if current + n > self.settings.max_reels_per_workspace:
            raise ImportErrorForUser(
                f"A library can hold up to {self.settings.max_reels_per_workspace:,} reels."
            )

    # ------------------------------------------------------------- write

    def enrich_with_ai(self, workspace_id: str) -> int:
        """Tag and embed any reel that doesn't have an embedding yet.

        A no-op whenever AI is turned off, so Dhoondo works the same
        with or without an API key.
        """
        if not self.ai.enabled:
            return 0
        candidates = [r for r in self.store.all(workspace_id) if r.embedding is None]
        if not candidates:
            return 0
        for r in candidates:
            if r.caption or r.notes:
                tagged = self.ai.tag(f"{r.caption}\n{r.notes}".strip())
                if tagged:
                    if tagged["topics"]:
                        r.topics = tagged["topics"]
                    r.keywords = tagged["keywords"]
                    r.summary = tagged["summary"]
        embeddings = self.ai.embed([r.search_text() for r in candidates])
        if embeddings:
            for r, vector in zip(candidates, embeddings):
                r.embedding = vector
        for r in candidates:
            self.store.update(workspace_id, r)
        return len(candidates)

    def import_file(
        self, workspace_id: str, filename: str, data: bytes, source: Optional[str] = None
    ) -> dict:
        self._writable(workspace_id)
        reels = parse_upload(filename, data, source)
        self._room_for(workspace_id, len(reels))
        self._understand(reels)
        added, skipped = self.store.add_many(workspace_id, reels)
        return {
            "found": len(reels),
            "added": added,
            "already_had": skipped,
            "saved": sum(1 for r in reels if SAVED in r.sources),
            "reposted": sum(1 for r in reels if REPOSTED in r.sources),
        }

    def add_reel(
        self,
        workspace_id: str,
        url: str,
        caption: str = "",
        notes: str = "",
        creator: str = "",
        source: str = "saved",
    ) -> Reel:
        self._writable(workspace_id)
        if source not in SOURCES:
            raise ImportErrorForUser("Choose whether you saved or reposted this reel.")
        parsed = parse_reel_url(url)
        if not parsed:
            raise ImportErrorForUser("That doesn't look like an Instagram reel or post link.")
        canonical, shortcode = parsed
        if any(r.shortcode == shortcode for r in self.store.all(workspace_id)):
            raise ImportErrorForUser("This reel is already in your Dhoondo library.")
        self._room_for(workspace_id, 1)
        reel = Reel(
            url=canonical,
            shortcode=shortcode,
            creator=creator.lstrip("@").strip()[:80],
            caption=caption.strip()[:4000],
            notes=notes.strip()[:2000],
            sources=[source],
        )
        self._understand([reel])
        self.store.add_many(workspace_id, [reel])
        return reel

    def edit_reel(
        self,
        workspace_id: str,
        reel_id: int,
        caption: Optional[str] = None,
        notes: Optional[str] = None,
        creator: Optional[str] = None,
        collection: Optional[str] = None,
    ) -> Reel:
        self._writable(workspace_id)
        reel = self.store.get(workspace_id, reel_id)
        if reel is None:
            raise NotFound("Reel not found.")
        if caption is not None:
            reel.caption = caption.strip()[:4000]
        if notes is not None:
            reel.notes = notes.strip()[:2000]
        if creator is not None:
            reel.creator = creator.lstrip("@").strip()[:80]
        if collection is not None:
            reel.collection = collection.strip()[:80]
        reel.topics = detect_topics(reel.search_text())
        reel.embedding = None
        self.store.update(workspace_id, reel)
        return reel

    def delete_reel(self, workspace_id: str, reel_id: int) -> bool:
        self._writable(workspace_id)
        return self.store.delete(workspace_id, reel_id)

    def wipe(self, workspace_id: str) -> int:
        self._writable(workspace_id)
        return self.store.delete_workspace(workspace_id)

    # -------------------------------------------------------------- read

    def search(
        self,
        workspace_id: str,
        query: str = "",
        topic: Optional[str] = None,
        limit: int = 30,
        source: Optional[str] = None,
    ) -> list[dict]:
        if source not in SOURCES:
            source = None
        version = self.store.version(workspace_id)
        index = self.search_engine.index_for(
            workspace_id, version, lambda: self.store.all(workspace_id)
        )
        query_embedding = None
        if index.embedding_matrix is not None and query.strip() and self.ai.enabled:
            embedded = self.ai.embed([query])
            if embedded:
                query_embedding = embedded[0]
        hits = run_search(
            index, query=query, topic=topic, limit=limit, source=source, query_embedding=query_embedding
        )
        return [h.to_public() for h in hits]

    def recent(self, workspace_id: str, offset: int = 0, limit: int = 50) -> list[dict]:
        return [r.to_public() for r in self.store.list(workspace_id, offset=offset, limit=limit)]

    def stats(self, workspace_id: str) -> dict:
        reels = self.store.all(workspace_id)
        topic_counts: dict[str, int] = {}
        for r in reels:
            for t in r.topics:
                topic_counts[t] = topic_counts.get(t, 0) + 1
        topics_sorted = sorted(topic_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        return {
            "total": len(reels),
            "with_details": sum(1 for r in reels if r.caption or r.notes),
            "saved": sum(1 for r in reels if SAVED in r.sources),
            "reposted": sum(1 for r in reels if REPOSTED in r.sources),
            "topics": [
                {"name": name, "emoji": TOPIC_EMOJI.get(name, ""), "count": count}
                for name, count in topics_sorted
            ],
            "ai_enabled": self.ai.enabled,
            "read_only": workspace_id == DEMO_WORKSPACE,
        }
