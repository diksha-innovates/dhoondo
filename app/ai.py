"""Optional AI enrichment: topic/keyword tagging and embeddings.

Uses only the standard library (urllib) so no vendor SDK is required -
any OpenAI-compatible endpoint works. Every failure mode (no key, bad
key, network error, malformed response) degrades to "AI is off" rather
than crashing the app; Dhoondo is fully usable without it.
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Optional

from app.config import Settings
from app.topics import TOPICS

logger = logging.getLogger("dhoondo.ai")

_MAX_TEXT_CHARS = 2000
_EMBED_BATCH_SIZE = 96


class AIClient:
    def __init__(self, settings: Settings):
        self._settings = settings

    @property
    def enabled(self) -> bool:
        return self._settings.ai_enabled

    def _post(self, path: str, payload: dict, timeout: int = 30) -> Optional[dict]:
        url = self._settings.ai_base_url.rstrip("/") + path
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._settings.ai_api_key}",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
            logger.warning("AI request to %s failed: %s", path, exc)
            return None

    def embed(self, texts: list[str]) -> Optional[list[list[float]]]:
        if not self.enabled or not texts:
            return None
        vectors: list[Optional[list[float]]] = [None] * len(texts)
        for start in range(0, len(texts), _EMBED_BATCH_SIZE):
            batch = texts[start : start + _EMBED_BATCH_SIZE]
            cleaned = [(t or " ")[:_MAX_TEXT_CHARS] or " " for t in batch]
            result = self._post(
                "/embeddings", {"model": self._settings.ai_embed_model, "input": cleaned}
            )
            if result is None:
                return None
            items = result.get("data", [])
            if len(items) != len(batch):
                return None
            for item in sorted(items, key=lambda it: it.get("index", 0)):
                idx = start + item.get("index", 0)
                vectors[idx] = item.get("embedding")
        if any(v is None for v in vectors):
            return None
        return vectors  # type: ignore[return-value]

    def tag(self, text: str) -> Optional[dict]:
        if not self.enabled or not text:
            return None
        topic_names = ", ".join(TOPICS.keys())
        system_prompt = (
            "You label saved Instagram reels so they can be found later by search. "
            f"Reply as JSON: {{\"topics\": up to 3 topics chosen only from this list "
            f"[{topic_names}], \"keywords\": up to 8 short search words, "
            '"summary": "one plain sentence describing the reel"}.'
        )
        result = self._post(
            "/chat/completions",
            {
                "model": self._settings.ai_chat_model,
                "temperature": 0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": text[:_MAX_TEXT_CHARS]},
                ],
            },
        )
        if result is None:
            return None
        try:
            content = result["choices"][0]["message"]["content"]
            parsed = json.loads(content)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError):
            return None

        topics = [t for t in parsed.get("topics", []) if t in TOPICS][:3]
        keywords = [str(k)[:40] for k in parsed.get("keywords", [])][:8]
        summary = str(parsed.get("summary", ""))[:300]
        return {"topics": topics, "keywords": keywords, "summary": summary}
