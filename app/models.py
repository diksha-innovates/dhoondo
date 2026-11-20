"""Data classes shared by the storage, search and API layers."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional


@dataclass
class Reel:
    url: str
    shortcode: str
    creator: str = ""
    caption: str = ""
    notes: str = ""
    collection: str = ""
    sources: list[str] = field(default_factory=lambda: ["saved"])
    saved_at: Optional[int] = None
    topics: list[str] = field(default_factory=list)
    summary: str = ""
    keywords: list[str] = field(default_factory=list)
    embedding: Optional[list[float]] = None
    id: Optional[int] = None
    workspace_id: str = ""

    def search_text(self) -> str:
        """Everything about this reel worth matching a query against.

        Kept as one blob (rather than per-field search) because the
        ranking signals in search.py all operate on a single text field.
        """
        creator_words = self.creator.replace("_", " ").replace(".", " ")
        parts = [
            self.caption,
            self.notes,
            self.summary,
            self.collection,
            " ".join(self.topics),
            " ".join(self.keywords),
            creator_words,
        ]
        return "\n".join(p for p in parts if p)

    def to_public(self) -> dict:
        data = asdict(self)
        data.pop("embedding", None)
        data.pop("workspace_id", None)
        return data


@dataclass
class SearchHit:
    reel: Reel
    score: float
    matched_topics: list[str]

    def to_public(self) -> dict:
        data = self.reel.to_public()
        data["score"] = round(self.score, 4)
        data["matched_topics"] = self.matched_topics
        return data
