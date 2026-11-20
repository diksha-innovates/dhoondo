"""Reel storage, behind a small interface so SQLite can be swapped later.

See docs/SCALING.txt for what a Postgres-backed ReelStore would change.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Optional, Protocol

from app.models import Reel


class ReelStore(Protocol):
    def add_many(self, workspace_id: str, reels: list[Reel]) -> tuple[int, int]: ...

    def list(self, workspace_id: str, offset: int = 0, limit: int = 50) -> list[Reel]: ...

    def all(self, workspace_id: str) -> list[Reel]: ...

    def get(self, workspace_id: str, reel_id: int) -> Optional[Reel]: ...

    def update(self, workspace_id: str, reel: Reel) -> None: ...

    def delete(self, workspace_id: str, reel_id: int) -> bool: ...

    def delete_workspace(self, workspace_id: str) -> int: ...

    def count(self, workspace_id: str) -> int: ...

    def version(self, workspace_id: str) -> int: ...


def _row_to_reel(row: sqlite3.Row) -> Reel:
    embedding_raw = row["embedding"]
    return Reel(
        id=row["id"],
        workspace_id=row["workspace_id"],
        shortcode=row["shortcode"],
        url=row["url"],
        creator=row["creator"] or "",
        caption=row["caption"] or "",
        notes=row["notes"] or "",
        collection=row["collection"] or "",
        sources=json.loads(row["sources"] or '["saved"]'),
        saved_at=row["saved_at"],
        topics=json.loads(row["topics"] or "[]"),
        summary=row["summary"] or "",
        keywords=json.loads(row["keywords"] or "[]"),
        embedding=json.loads(embedding_raw) if embedding_raw else None,
    )


class SQLiteReelStore:
    """SQLite-backed ReelStore.

    A single shared connection guarded by a lock. SQLite handles
    concurrent readers fine, but one writer at a time keeps this simple
    for a project this size. Swap in a Postgres store implementing the
    same ReelStore protocol when more than one server process needs to
    write (see docs/SCALING.txt).
    """

    def __init__(self, path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        if self.path != ":memory:":
            self._conn.execute("PRAGMA journal_mode=WAL")
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS reels (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    workspace_id TEXT NOT NULL,
                    shortcode TEXT NOT NULL,
                    url TEXT NOT NULL,
                    creator TEXT NOT NULL DEFAULT '',
                    caption TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    collection TEXT NOT NULL DEFAULT '',
                    sources TEXT NOT NULL DEFAULT '["saved"]',
                    saved_at INTEGER,
                    topics TEXT NOT NULL DEFAULT '[]',
                    summary TEXT NOT NULL DEFAULT '',
                    keywords TEXT NOT NULL DEFAULT '[]',
                    embedding TEXT,
                    UNIQUE(workspace_id, shortcode)
                )
                """
            )
            self._migrate()
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_reels_ws ON reels(workspace_id, saved_at DESC)"
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS workspace_versions (
                    workspace_id TEXT PRIMARY KEY,
                    version INTEGER NOT NULL
                )
                """
            )
            self._conn.commit()

    def _migrate(self) -> None:
        """Add columns missing from databases created by an older version.

        Older Dhoondo databases only tracked "saved" reels and had no
        AI-keyword column; this lets those files open without a manual
        migration step.
        """
        cols = {row[1] for row in self._conn.execute("PRAGMA table_info(reels)")}
        if "sources" not in cols:
            self._conn.execute(
                "ALTER TABLE reels ADD COLUMN sources TEXT NOT NULL DEFAULT '[\"saved\"]'"
            )
        if "keywords" not in cols:
            self._conn.execute("ALTER TABLE reels ADD COLUMN keywords TEXT NOT NULL DEFAULT '[]'")

    def _bump_version_locked(self, workspace_id: str) -> None:
        self._conn.execute(
            """
            INSERT INTO workspace_versions (workspace_id, version) VALUES (?, 1)
            ON CONFLICT(workspace_id) DO UPDATE SET version = version + 1
            """,
            (workspace_id,),
        )

    def add_many(self, workspace_id: str, reels: list[Reel]) -> tuple[int, int]:
        added = 0
        skipped = 0
        changed_any = False
        with self._lock:
            for r in reels:
                sources_json = json.dumps(sorted(set(r.sources)))
                cur = self._conn.execute(
                    """
                    INSERT OR IGNORE INTO reels
                        (workspace_id, shortcode, url, creator, caption, notes, collection,
                         sources, saved_at, topics, summary, keywords, embedding)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        workspace_id,
                        r.shortcode,
                        r.url,
                        r.creator,
                        r.caption,
                        r.notes,
                        r.collection,
                        sources_json,
                        r.saved_at,
                        json.dumps(r.topics),
                        r.summary,
                        json.dumps(r.keywords),
                        json.dumps(r.embedding) if r.embedding is not None else None,
                    ),
                )
                if cur.rowcount == 1:
                    added += 1
                    changed_any = True
                    r.id = cur.lastrowid
                    r.workspace_id = workspace_id
                else:
                    skipped += 1
                    row = self._conn.execute(
                        "SELECT id, sources FROM reels WHERE workspace_id=? AND shortcode=?",
                        (workspace_id, r.shortcode),
                    ).fetchone()
                    existing_sources = set(json.loads(row["sources"] or "[]"))
                    merged = existing_sources | set(r.sources)
                    if merged != existing_sources:
                        self._conn.execute(
                            "UPDATE reels SET sources=? WHERE id=?",
                            (json.dumps(sorted(merged)), row["id"]),
                        )
                        changed_any = True
                    r.id = row["id"]
                    r.workspace_id = workspace_id
            if changed_any:
                self._bump_version_locked(workspace_id)
            self._conn.commit()
        return added, skipped

    def list(self, workspace_id: str, offset: int = 0, limit: int = 50) -> list[Reel]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM reels WHERE workspace_id = ?
                ORDER BY COALESCE(saved_at, 0) DESC, id DESC
                LIMIT ? OFFSET ?
                """,
                (workspace_id, limit, offset),
            ).fetchall()
            return [_row_to_reel(r) for r in rows]

    def all(self, workspace_id: str) -> list[Reel]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM reels WHERE workspace_id = ? ORDER BY id", (workspace_id,)
            ).fetchall()
            return [_row_to_reel(r) for r in rows]

    def get(self, workspace_id: str, reel_id: int) -> Optional[Reel]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM reels WHERE workspace_id = ? AND id = ?", (workspace_id, reel_id)
            ).fetchone()
            return _row_to_reel(row) if row else None

    def update(self, workspace_id: str, reel: Reel) -> None:
        with self._lock:
            self._conn.execute(
                """
                UPDATE reels SET creator=?, caption=?, notes=?, collection=?, sources=?,
                    saved_at=?, topics=?, summary=?, keywords=?, embedding=?
                WHERE workspace_id=? AND id=?
                """,
                (
                    reel.creator,
                    reel.caption,
                    reel.notes,
                    reel.collection,
                    json.dumps(sorted(set(reel.sources))),
                    reel.saved_at,
                    json.dumps(reel.topics),
                    reel.summary,
                    json.dumps(reel.keywords),
                    json.dumps(reel.embedding) if reel.embedding is not None else None,
                    workspace_id,
                    reel.id,
                ),
            )
            self._bump_version_locked(workspace_id)
            self._conn.commit()

    def delete(self, workspace_id: str, reel_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM reels WHERE workspace_id=? AND id=?", (workspace_id, reel_id)
            )
            if cur.rowcount:
                self._bump_version_locked(workspace_id)
            self._conn.commit()
            return cur.rowcount > 0

    def delete_workspace(self, workspace_id: str) -> int:
        with self._lock:
            cur = self._conn.execute("DELETE FROM reels WHERE workspace_id=?", (workspace_id,))
            n = cur.rowcount
            if n:
                self._bump_version_locked(workspace_id)
            self._conn.commit()
            return n

    def count(self, workspace_id: str) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) AS n FROM reels WHERE workspace_id = ?", (workspace_id,)
            ).fetchone()
            return row["n"]

    def version(self, workspace_id: str) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT version FROM workspace_versions WHERE workspace_id = ?", (workspace_id,)
            ).fetchone()
            return row["version"] if row else 0
