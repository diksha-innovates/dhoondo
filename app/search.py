"""Hybrid search: word coverage + character n-grams + topics + embeddings.

Four independent signals are blended so that typos, synonyms, and the
exact words all have a path to a match. See docs/ARCHITECTURE.txt for
the reasoning behind each one.
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.models import Reel, SearchHit
from app.topics import RELATED, SYNONYMS, topic_scores

WEIGHTS = {"word": 0.45, "char": 0.20, "topic": 0.35, "meaning": 0.55}


@dataclass
class SearchIndex:
    reels: list[Reel]
    word_vectorizer: Optional[TfidfVectorizer]
    word_matrix: Optional[object]
    char_vectorizer: Optional[TfidfVectorizer]
    char_matrix: Optional[object]
    embedding_matrix: Optional[np.ndarray]

    @property
    def n_reels(self) -> int:
        return len(self.reels)


def build_index(reels: list[Reel]) -> SearchIndex:
    texts = [r.search_text().lower() for r in reels]

    word_vectorizer: Optional[TfidfVectorizer] = TfidfVectorizer(
        ngram_range=(1, 2), sublinear_tf=True, stop_words="english", token_pattern=r"(?u)\b\w+\b"
    )
    try:
        word_matrix = word_vectorizer.fit_transform(texts)
    except ValueError:
        word_vectorizer, word_matrix = None, None

    char_vectorizer: Optional[TfidfVectorizer] = TfidfVectorizer(
        analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True
    )
    try:
        char_matrix = char_vectorizer.fit_transform(texts)
    except ValueError:
        char_vectorizer, char_matrix = None, None

    embedding_matrix = None
    if reels and all(r.embedding is not None for r in reels):
        raw = np.array([r.embedding for r in reels], dtype=float)
        norms = np.linalg.norm(raw, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        embedding_matrix = raw / norms

    return SearchIndex(reels, word_vectorizer, word_matrix, char_vectorizer, char_matrix, embedding_matrix)


def _coverage(index: SearchIndex, query: str) -> np.ndarray:
    """How much of the query is "covered" by each reel's own words.

    Every distinct query word is a "slot". A slot is filled for a reel
    if that reel contains the word (or one of its known synonyms). A
    query word Dhoondo has never seen is still a slot - it just can
    never be filled - so unfamiliar words quietly lower every score
    instead of being ignored.
    """
    n = index.n_reels
    vec = index.word_vectorizer
    if vec is None or not query.strip() or n == 0:
        return np.zeros(n)

    vocab = vec.vocabulary_
    idf = vec.idf_
    mean_idf = float(np.mean(idf)) if len(idf) else 1.0

    preprocess = vec.build_preprocessor()
    tokenize = vec.build_tokenizer()
    stop_words = vec.get_stop_words() or set()
    tokens = [t for t in tokenize(preprocess(query)) if t not in stop_words]
    unigrams = sorted(set(tokens))
    if not unigrams:
        return np.zeros(n)

    filled_weight = np.zeros(n)
    total_weight = 0.0
    for term in unigrams:
        columns = []
        if term in vocab:
            columns.append(vocab[term])
        for synonym in SYNONYMS.get(term, []):
            if synonym in vocab:
                columns.append(vocab[synonym])
        if not columns:
            total_weight += mean_idf
            continue
        weight = max(idf[c] for c in columns)
        total_weight += weight
        sub = index.word_matrix[:, columns]
        filled_mask = np.asarray((sub != 0).sum(axis=1)).ravel() > 0
        filled_weight += filled_mask * weight

    if total_weight == 0:
        return np.zeros(n)
    return filled_weight / total_weight


def run_search(
    index: SearchIndex,
    query: str = "",
    topic: Optional[str] = None,
    limit: int = 30,
    source: Optional[str] = None,
    query_embedding: Optional[list[float]] = None,
) -> list[SearchHit]:
    n = index.n_reels
    reels = index.reels

    mask = np.ones(n, dtype=bool)
    if topic:
        mask &= np.array([topic in r.topics for r in reels], dtype=bool)
    if source:
        mask &= np.array([source in r.sources for r in reels], dtype=bool)

    query = (query or "").strip()
    if not query:
        hits = [SearchHit(reels[i], 1.0, []) for i in range(n) if mask[i]]
        hits.sort(key=lambda h: (-(h.reel.saved_at or 0), -(h.reel.id or 0)))
        return hits[:limit]

    coverage = _coverage(index, query)
    word_cos = np.zeros(n)
    if index.word_vectorizer is not None:
        qv = index.word_vectorizer.transform([query.lower()])
        word_cos = cosine_similarity(qv, index.word_matrix).ravel()
    word_score = 0.8 * coverage + 0.2 * word_cos

    char_score = np.zeros(n)
    if index.char_vectorizer is not None:
        qc = index.char_vectorizer.transform([query.lower()])
        char_score = cosine_similarity(qc, index.char_matrix).ravel()

    q_topics: dict[str, float] = dict(topic_scores(query))
    additions: dict[str, float] = {}
    for t, s in q_topics.items():
        for related in RELATED.get(t, []):
            additions[related] = additions.get(related, 0.0) + 0.5 * s
    for t, add in additions.items():
        q_topics[t] = q_topics.get(t, 0) + add

    topic_score = np.zeros(n)
    matched_topics: list[list[str]] = [[] for _ in range(n)]
    if q_topics:
        max_val = max(q_topics.values())
        for i, r in enumerate(reels):
            best = 0.0
            matched = []
            for rank, t in enumerate(r.topics):
                if t in q_topics:
                    matched.append(t)
                    strength = (q_topics[t] / max_val) * (1.0 if rank == 0 else 0.75)
                    best = max(best, strength)
            topic_score[i] = best
            matched_topics[i] = matched

    meaning_score = np.zeros(n)
    if index.embedding_matrix is not None and query_embedding is not None:
        qe = np.array(query_embedding, dtype=float)
        norm = np.linalg.norm(qe)
        if norm > 0:
            qe = qe / norm
        meaning_score = index.embedding_matrix @ qe

    score = (
        WEIGHTS["word"] * word_score
        + WEIGHTS["char"] * char_score
        + WEIGHTS["topic"] * topic_score
        + WEIGHTS["meaning"] * meaning_score
    )
    relevant = (word_score > 0.15) | (char_score > 0.22) | (topic_score > 0) | (meaning_score > 0.35)
    keep = mask & relevant

    indices = sorted(np.where(keep)[0].tolist(), key=lambda i: -score[i])
    return [SearchHit(reels[i], float(score[i]), matched_topics[i]) for i in indices[:limit]]


class SearchEngine:
    """Per-workspace search index cache, keyed by the store's version counter."""

    def __init__(self, max_entries: int = 256):
        self._max_entries = max_entries
        self._cache: "OrderedDict[str, tuple[int, SearchIndex]]" = OrderedDict()
        self._lock = threading.Lock()

    def index_for(self, workspace_id: str, version: int, load_fn: Callable[[], list[Reel]]) -> SearchIndex:
        with self._lock:
            cached = self._cache.get(workspace_id)
            if cached is not None and cached[0] == version:
                self._cache.move_to_end(workspace_id)
                return cached[1]

        index = build_index(load_fn())
        with self._lock:
            self._cache[workspace_id] = (version, index)
            self._cache.move_to_end(workspace_id)
            while len(self._cache) > self._max_entries:
                self._cache.popitem(last=False)
        return index
