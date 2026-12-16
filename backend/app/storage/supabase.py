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

# Tables (001_init.sql) and the columns the code relies on (incl. 002_job_payload.sql).
# Used by the readiness check.
EXPECTED_COLUMNS: dict[str, str] = {
    "api_results": "id,cache_key,response",
    "api_jobs": "id,cache_key,status,activity_id,request_payload",
    "credit_ledger": "id,credits_estimated,status",
}
EXPECTED_TABLES: tuple[str, ...] = tuple(EXPECTED_COLUMNS)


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
    missing_columns: list[str] = []
    try:
        for table, columns in EXPECTED_COLUMNS.items():
            resp = await client.get(
                f"{base}/{table}",
                params={"select": columns, "limit": "1"},
                headers=auth_headers(settings),
            )
            if resp.status_code in (401, 403):
                return {"ok": False, "error": "unauthorized",
                        "detail": f"Supabase rejected the secret key (HTTP {resp.status_code})."}
            if resp.status_code == 404:
                missing.append(table)
            elif resp.status_code == 400 and _is_missing_column(resp):
                missing_columns.append(f"{table}: {_error_message(resp)}")
            elif not resp.is_success:
                return {"ok": False, "error": f"http_{resp.status_code}",
                        "detail": _error_message(resp)}
    except httpx.HTTPError as exc:
        return {"ok": False, "error": type(exc).__name__, "detail": "Supabase is unreachable."}

    result = {
        "ok": not missing and not missing_columns,
        "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        "missing_tables": missing,
    }
    if missing_columns:
        result["missing_columns"] = missing_columns
        result["detail"] = "Database schema is out of date: run the pending files in backend/migrations/."
    return result


def _is_missing_column(resp: httpx.Response) -> bool:
    try:
        body = resp.json()
    except ValueError:
        return False
    return body.get("code") in ("42703", "PGRST204") or "column" in str(body.get("message", ""))


def _error_message(resp: httpx.Response) -> str:
    try:
        return str(resp.json().get("message", ""))[:200]
    except ValueError:
        return resp.text[:200]


class SupabaseError(RuntimeError):
    """A Data API request failed."""


class SupabaseStore:
    """Minimal async helpers over the Supabase Data API (PostgREST).

    Filters use PostgREST syntax, e.g. ``{"cache_key": "eq.abc"}``.
    """

    def __init__(self, http: httpx.AsyncClient, settings: Settings) -> None:
        if not settings.supabase_rest_url or not settings.supabase_secret_key:
            raise SupabaseError("Supabase is not configured")
        self._http = http
        self._base = settings.supabase_rest_url
        self._headers = auth_headers(settings)

    async def select(self, table: str, params: dict[str, str]) -> list[dict]:
        resp = await self._http.get(f"{self._base}/{table}", params=params, headers=self._headers)
        return self._check(resp, f"select {table}")

    async def insert(self, table: str, row: dict, *, upsert_on: str | None = None) -> dict:
        headers = {**self._headers, "Prefer": "return=representation"}
        params = {}
        if upsert_on:
            # Keep the existing row if the unique key already exists.
            headers["Prefer"] += ",resolution=ignore-duplicates"
            params["on_conflict"] = upsert_on
        resp = await self._http.post(
            f"{self._base}/{table}", json=row, params=params, headers=headers
        )
        rows = self._check(resp, f"insert {table}")
        return rows[0] if rows else {}

    async def update(self, table: str, filters: dict[str, str], values: dict) -> list[dict]:
        headers = {**self._headers, "Prefer": "return=representation"}
        resp = await self._http.patch(
            f"{self._base}/{table}", params=filters, json=values, headers=headers
        )
        return self._check(resp, f"update {table}")

    @staticmethod
    def _check(resp: httpx.Response, action: str) -> list[dict]:
        if not resp.is_success:
            raise SupabaseError(f"Supabase {action} failed: HTTP {resp.status_code} {_error_message(resp)}")
        if not resp.content:
            return []
        data = resp.json()
        return data if isinstance(data, list) else [data]
