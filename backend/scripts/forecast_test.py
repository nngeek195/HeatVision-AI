"""One-off test: does FortyGuard return heatmap data for a FUTURE date? (approved Phase 5 test)

  .venv/bin/python -m scripts.forecast_test          # from backend/

Our own request validation rejects future dates, so this script builds the payload
directly, but still reserves credits through the CreditGuard and records the
outcome in credit_ledger. A rejected (4xx) or failed task is free; a completed one
costs 4,220 credits. Writes evaluation/api/results/phase5_forecast_test.json.
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone

import httpx

from app.config import PROJECT_ROOT, get_settings
from app.integrations.fortyguard.client import (
    FortyGuardClient, FortyGuardError, FortyGuardRejected, TaskFailed, TaskTimeout,
)
from app.integrations.fortyguard.models import make_cache_key
from app.services.areas import snapped_square
from app.services.credit_guard import CreditGuard
from app.storage.supabase import SupabaseStore

OUTPUT = PROJECT_ROOT / "evaluation/api/results/phase5_forecast_test.json"


async def main() -> int:
    settings = get_settings()
    future = (datetime.now(timezone.utc).date() + timedelta(days=2)).isoformat()
    ring = snapped_square(33.4484, -112.0740, 8)  # Phoenix showcase square
    payload = {
        "polygon_aoi": {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {},
                        "geometry": {"type": "Polygon", "coordinates": [ring]}}]},
        "date_time": {"start_date": future, "filter_type": 3},
        "granularity": 100, "analytic_type": "tcm",
    }
    report = {"run_at_utc": datetime.now(timezone.utc).isoformat(), "requested_date": future,
              "area": "Phoenix showcase 8 km square", "filter_type": 3}
    async with httpx.AsyncClient(timeout=60) as http:
        store = SupabaseStore(http, settings)
        client = FortyGuardClient(http, settings.fortyguard_api_key.get_secret_value(), settings.fortyguard_base_url)
        guard = CreditGuard(store, client, settings)
        before = (await guard.usage(force=True))["credits_used"]
        async with guard.lock:
            ledger_id, _ = await guard.reserve("/v1/heatmap")
        try:
            activity = await client.submit("/v1/heatmap", payload)
            report["submitted"] = True
            await guard.mark(ledger_id, "submitted", activity)
            try:
                result = await client.wait_for(activity, poll_interval=3, timeout=300)
                features = (result.get("map_data") or {}).get("features") or []
                report.update({"outcome": "completed", "n_tiles": len(features),
                               "temperature_stats": (result.get("stats_data") or {}).get("temperature_stats")})
                await store.insert("api_results", {
                    "cache_key": make_cache_key("/v1/heatmap", payload), "endpoint": "/v1/heatmap",
                    "request_payload": payload, "response": result, "activity_id": activity}, upsert_on="cache_key")
                await guard.mark(ledger_id, "completed", activity)
            except TaskFailed as exc:
                report.update({"outcome": "task_failed (free)", "message": str(exc)[:500]})
                await guard.mark(ledger_id, "failed", activity)
            except TaskTimeout as exc:
                report.update({"outcome": "timeout", "message": str(exc)})
        except FortyGuardRejected as exc:
            report.update({"submitted": False, "outcome": "rejected (free)", "http_status": exc.status_code,
                           "message": str(exc)[:500]})
            await guard.mark(ledger_id, "rejected")
        except FortyGuardError as exc:
            report.update({"submitted": False, "outcome": "error", "message": str(exc)[:500]})
            await guard.mark(ledger_id, "failed")
        await asyncio.sleep(2)
        after = (await guard.usage(force=True))["credits_used"]
    report["credits_spent"] = after - before
    OUTPUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
