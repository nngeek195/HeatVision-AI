"""Supabase access through the Data API (PostgREST over HTTPS).

Direct PostgreSQL connections (ports 5432/6543) were blocked on the development
network, while HTTPS works everywhere, so the backend talks to Supabase over
HTTPS using the project's *secret* key. That key bypasses Row Level Security and
must only ever live on the server.
"""

from __future__ import annotations

import time

import httpx

from app.config import Settings, get_settings

# Tables created by migrations/001_init.sql. Used by the readiness check.
EXPECTED_TABLES: tuple[str, ...] = ("api_results", "api_jobs", "credit_ledger")


def auth_headers(settings: Settings) -> dict[str, str]:
    key = settings.supabase_secret_key.get_secret_value() if settings.supabase_secret_key else ""
    headers = {"apikey": key}
    # Legacy service_role keys are JWTs and also need the Authorization header.
    # New-style `sb_secret_...` keys are sent via `apikey` only.
    if key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {key}"
    return headers


async def check_supabase(client: httpx.AsyncClient, settings: Settings | None = None) -> dict:
    """Confirm the Data API is reachable and every expected table exists. Never raises."""
    settings = settings or get_settings()
    base = settings.supabase_rest_url
    if not base or not settings.supabase_secret_key:
        return {
            "ok": False,
            "error": "not_configured",
            "detail": "Set NEXT_PUBLIC_SUPABASE_URL and SUPABASE_SECRET_KEY.",
        }

    started = time.perf_counter()
    missing: list[str] = []
    try:
        for table in EXPECTED_TABLES:
            resp = await client.get(
                f"{base}/{table}",
                params={"select": "id", "limit": "1"},
                headers=auth_headers(settings),
            )
            if resp.status_code in (401, 403):
                return {"ok": False, "error": "unauthorized",
                        "detail": f"Supabase rejected the secret key (HTTP {resp.status_code})."}
            if resp.status_code == 404:
                missing.append(table)
            elif not resp.is_success:
                return {"ok": False, "error": f"http_{resp.status_code}",
                        "detail": _error_message(resp)}
    except httpx.HTTPError as exc:
        return {"ok": False, "error": type(exc).__name__, "detail": "Supabase is unreachable."}

    return {
        "ok": not missing,
        "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        "missing_tables": missing,
    }


def _error_message(resp: httpx.Response) -> str:
    try:
        return str(resp.json().get("message", ""))[:200]
    except ValueError:
        return resp.text[:200]
