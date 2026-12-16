"""Test doubles: an in-memory Supabase store and a scripted FortyGuard API."""

from __future__ import annotations

import itertools
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

import httpx

from app.integrations.fortyguard.client import FortyGuardClient


class FakeStore:
    """Implements the subset of PostgREST filters SupabaseStore callers use."""

    def __init__(self) -> None:
        self.tables: dict[str, list[dict]] = {"api_results": [], "api_jobs": [], "credit_ledger": []}
        self._ids = itertools.count(1)

    async def select(self, table: str, params: dict[str, str]) -> list[dict]:
        rows = [r for r in self.tables[table] if _matches(r, params)]
        if params.get("order", "").endswith(".desc"):
            rows.sort(key=lambda r: r["created_at"], reverse=True)
        if "limit" in params:
            rows = rows[: int(params["limit"])]
        return [dict(r) for r in rows]

    async def insert(self, table: str, row: dict, *, upsert_on: str | None = None) -> dict:
        if upsert_on and any(r[upsert_on] == row[upsert_on] for r in self.tables[table]):
            return {}
        new = {"created_at": datetime.now(timezone.utc).isoformat(), "activity_id": None, **row}
        if table == "api_jobs":
            new.setdefault("id", str(uuid.uuid4()))
            new.setdefault("error", None)
        else:
            new.setdefault("id", next(self._ids))
        self.tables[table].append(new)
        return dict(new)

    async def update(self, table: str, filters: dict[str, str], values: dict) -> list[dict]:
        hits = [r for r in self.tables[table] if _matches(r, filters)]
        for r in hits:
            r.update(values)
        return [dict(r) for r in hits]


def _matches(row: dict, params: dict[str, str]) -> bool:
    for key, cond in params.items():
        if key in ("select", "order", "limit"):
            continue
        op, _, value = cond.partition(".")
        actual = row.get(key)
        if op == "eq" and str(actual) != value:
            return False
        if op == "in" and str(actual) not in value.strip("()").split(","):
            return False
        if op == "is" and value == "null" and actual is not None:
            return False
        if op == "gte" and not (actual is not None and actual >= value):
            return False
        if op == "lt" and not (actual is not None and actual < value):
            return False
    return True


USAGE_BODY = {
    "api_key": None,
    "subscription_id": "sub_secret_should_not_leak",
    "plan_details": {"plan_type": "Premium", "cycle_type": "One-Time", "active": True,
                     "credits_reset_date": "Jan 14, 2027"},
    "credit_summary": {"total_available_credits": 1_000_000, "total_credits_used": 4220,
                       "total_remaining_credits": 995_780},
    "credits_by_product": {"api": 4220, "mcp": 0, "unlabelled": 0},
}

HEATMAP_RESULT = {
    "map_data": {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"tile_id": 0, "average_temperature": 27.4,
                                           "min_temperature": 27.4, "max_temperature": 27.4},
         "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}}]},
    "stats_data": {"temperature_stats": {"minimum": 27.4, "maximum": 27.4, "mean": 27.4,
                                         "standard_deviation": 0.0}},
}


class ScriptedFortyGuard:
    """httpx MockTransport handler that behaves like the FortyGuard API."""

    def __init__(self) -> None:
        self.calls: list[httpx.Request] = []
        self.submit_status = 200
        self.status_sequence: list[tuple[int, dict | None]] = [
            (404, None),
            (200, {"status": "Processing"}),
            (200, {"status": "Completed", "result": HEATMAP_RESULT}),
        ]
        self.usage_status = 200
        self.usage_body: dict = USAGE_BODY
        self._activity = itertools.count(1)

    @property
    def submissions(self) -> list[httpx.Request]:
        return [r for r in self.calls if r.method == "POST" and r.url.path.startswith("/v1/")
                and "system" not in r.url.path]

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        path = request.url.path
        if path == "/v1/system/fetch-api-key-usage":
            return httpx.Response(self.usage_status, json=self.usage_body)
        if request.method == "POST":
            if self.submit_status != 200:
                return httpx.Response(self.submit_status, json={"error": True, "message": "bad request"})
            return httpx.Response(200, json={"data": {"activity_id": f"act-{next(self._activity)}"}})
        if path.startswith("/v1/status/"):
            code, data = self.status_sequence.pop(0) if len(self.status_sequence) > 1 \
                else self.status_sequence[0]
            if code == 404:
                return httpx.Response(404, json={"message": "not found"})
            return httpx.Response(code, json={"data": data})
        return httpx.Response(500)


def make_client(handler: Callable[[httpx.Request], httpx.Response]) -> tuple[FortyGuardClient, httpx.AsyncClient]:
    http = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="https://fg.test")
    client = FortyGuardClient(http, "fg-test-key", "https://fg.test", max_retries=2, backoff_s=0)
    return client, http


def any_value(_: Any) -> bool:
    return True
