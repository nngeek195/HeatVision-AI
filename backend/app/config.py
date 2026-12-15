"""Application settings, loaded from environment variables and the project-root `.env`.

Secrets are typed as `SecretStr`, so they are masked in `repr()`, logs and
tracebacks. Read them with `.get_secret_value()` only at the point of use.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import ClassVar

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # .env also holds frontend / tooling variables
    )

    # --- App
    app_name: str = "HeatVision AI API"
    app_version: str = "0.1.0"
    cors_origins: list[str] = Field(default=["http://localhost:3010"])

    # --- FortyGuard
    fortyguard_api_key: SecretStr | None = None
    fortyguard_base_url: str = "https://api.fortyguard.com"

    # --- Qwen (OpenAI-compatible endpoint)
    qwen_api_base: str | None = None
    qwen_api_key: SecretStr | None = None
    qwen_model_name: str | None = None

    # --- Supabase (Data API over HTTPS, backend-only access)
    # The project URL is public; the secret key must never reach the browser.
    next_public_supabase_url: str | None = None
    supabase_secret_key: SecretStr | None = None

    # Variables that must be present for the platform to be fully functional.
    REQUIRED: ClassVar[tuple[str, ...]] = (
        "fortyguard_api_key",
        "qwen_api_base",
        "qwen_api_key",
        "qwen_model_name",
        "next_public_supabase_url",
        "supabase_secret_key",
    )

    def missing_required(self) -> list[str]:
        """Names (upper-case env-var form) of required settings that are empty."""
        missing = []
        for name in self.REQUIRED:
            value = getattr(self, name)
            if isinstance(value, SecretStr):
                value = value.get_secret_value()
            if not value:
                missing.append(name.upper())
        return missing

    @property
    def supabase_rest_url(self) -> str | None:
        """Base URL of the Supabase Data API (PostgREST)."""
        if not self.next_public_supabase_url:
            return None
        return f"{self.next_public_supabase_url.rstrip('/')}/rest/v1"


@lru_cache
def get_settings() -> Settings:
    return Settings()
