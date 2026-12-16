"""Application settings, loaded from environment variables and the project-root `.env`.

Secrets are typed as `SecretStr`, so they are masked in `repr()`, logs and
tracebacks. Read them with `.get_secret_value()` only at the point of use.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import ClassVar, Literal

from pydantic import AliasChoices, Field, SecretStr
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
    # Phase 6 hardening. Lists are JSON in the environment, e.g. CORS_ORIGINS='["https://app.example.org"]'.
    app_env: Literal["development", "production"] = "development"
    allowed_hosts: list[str] = Field(default=["*"])       # Host header allow-list (e.g. ["api.example.org"])
    trusted_proxies: list[str] = Field(default=[])        # IPs/CIDRs allowed to set X-Forwarded-For
    max_request_bytes: int = 512_000                      # chat: 12 × 4,000 chars fits comfortably
    report_retention_days: float = 7.0                    # generated PDFs are deleted after this age
    report_max_total_mb: float = 500.0                    # and the oldest go first above this total
    readiness_cache_s: float = 15.0                       # /health/ready hits Supabase 3×; throttle it
    # Raw FortyGuard pass-through routes and raw heatmap responses (FortyGuard terms: no public
    # pass-through API). OFF by default; enable only locally for development scripts.
    raw_api_enabled: bool = False

    # --- FortyGuard
    fortyguard_api_key: SecretStr | None = None
    fortyguard_base_url: str = "https://api.fortyguard.com"
    fortyguard_poll_interval_s: float = 3.0
    fortyguard_task_timeout_s: float = 600.0
    # Credit cost per completed task. Defaults are the documented Premium prices
    # (docs-api.fortyguard.com, Known Limitations); heatmap price was confirmed
    # by our own usage report (one heatmap = 4,220 credits).
    fortyguard_credits_heatmap: int = 4220
    fortyguard_credits_env_params: int = 2900

    # --- Credit budget guard (credits are a one-time allowance for this key)
    # No daily cap unless set (owner decision 2026-12-16; was 84,400). Set e.g. CREDIT_DAILY_CAP=84400 to re-enable.
    credit_daily_cap: int | None = None
    credit_min_reserve: int = 100_000       # never spend below this balance
    usage_cache_ttl_s: float = 300.0        # how long a usage lookup is trusted
    live_jobs_per_ip_per_hour: int = 12     # cache hits do not count; 12 allows a 6-day report + extras (was 5)

    # --- Input limits
    max_aoi_km2: float = 100.0              # user decision 2026-12-16; Premium cap is 50 mi² ≈ 129 km²
    max_estimated_tiles: int = 12_000       # area / granularity²; keeps responses ≲ 5 MB
    max_aoi_vertices: int = 500

    # --- AI assistant. Claude (Anthropic Messages API) is used when a Claude key is set;
    # otherwise the Qwen OpenAI-compatible endpoint below.
    claude_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("claude_api_key", "CLAUDE_API_KEY", "ANTHROPIC_API_KEY"))
    claude_model: str = "claude-opus-5-5"
    claude_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"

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
        if self.ai_provider is None:
            missing.append("CLAUDE_API_KEY")
        return missing

    @staticmethod
    def _filled(value) -> bool:
        if isinstance(value, SecretStr):
            value = value.get_secret_value()
        return bool(value)

    @property
    def ai_provider(self) -> Literal["claude", "qwen"] | None:
        """Which AI backend the assistant uses: Claude if its key is set, else Qwen if fully configured."""
        if self._filled(self.claude_api_key):
            return "claude"
        if all(self._filled(v) for v in (self.qwen_api_base, self.qwen_api_key, self.qwen_model_name)):
            return "qwen"
        return None

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def supabase_rest_url(self) -> str | None:
        """Base URL of the Supabase Data API (PostgREST)."""
        if not self.next_public_supabase_url:
            return None
        return f"{self.next_public_supabase_url.rstrip('/')}/rest/v1"


@lru_cache
def get_settings() -> Settings:
    return Settings()
