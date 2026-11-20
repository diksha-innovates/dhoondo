"""App configuration, read entirely from environment variables.

Everything lives in one frozen dataclass so the rest of the app has a
single, typed place to ask "what's configured?" instead of scattering
os.getenv() calls through the codebase.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _int_env(name: str, default: int) -> int:
    """Read an int env var, falling back to the default on bad input.

    Deployers sometimes set an env var to an empty string or typo a
    number; crashing the whole app over that is worse than ignoring it.
    """
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    database_path: Path = field(
        default_factory=lambda: Path(os.getenv("DHOONDO_DB_PATH", "data/dhoondo.db"))
    )
    ai_api_key: str = field(default_factory=lambda: os.getenv("DHOONDO_AI_API_KEY", ""))
    ai_base_url: str = field(
        default_factory=lambda: os.getenv("DHOONDO_AI_BASE_URL", "https://api.openai.com/v1")
    )
    ai_chat_model: str = field(
        default_factory=lambda: os.getenv("DHOONDO_AI_CHAT_MODEL", "gpt-4o-mini")
    )
    ai_embed_model: str = field(
        default_factory=lambda: os.getenv("DHOONDO_AI_EMBED_MODEL", "text-embedding-3-small")
    )
    max_upload_mb: int = field(default_factory=lambda: _int_env("DHOONDO_MAX_UPLOAD_MB", 25))
    max_reels_per_workspace: int = field(
        default_factory=lambda: _int_env("DHOONDO_MAX_REELS", 10000)
    )

    @property
    def ai_enabled(self) -> bool:
        return bool(self.ai_api_key)


def get_settings() -> Settings:
    return Settings()
