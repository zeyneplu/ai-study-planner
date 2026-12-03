"""Runtime configuration, read only from environment variables."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

DEFAULT_MODEL = "claude-opus-5-5"


@dataclass(frozen=True)
class Settings:
    api_key: str | None = field(default=None, repr=False)  # never printed
    model: str = DEFAULT_MODEL

    @property
    def use_mock(self) -> bool:
        """True when no API key is configured; the app then uses a mock LLM."""
        return self.api_key is None


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Build Settings from `env` (defaults to os.environ, after loading a local .env)."""
    if env is None:
        from dotenv import load_dotenv

        load_dotenv()
        env = os.environ
    api_key = env.get("ANTHROPIC_API_KEY", "").strip() or None
    model = env.get("ANTHROPIC_MODEL", "").strip() or DEFAULT_MODEL
    return Settings(api_key=api_key, model=model)
