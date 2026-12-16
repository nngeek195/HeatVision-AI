"""Import the pre-Phase 0 live heatmap (already paid for) into the result cache.

  .venv/bin/python -m scripts.import_existing_results      # from backend/

Rebuilds the exact request `scripts/test_heatmap.py` sent (official Diridon
parcel, 2024-07-15 14:00, filter_type 1, granularity 100, tcm) through the same
validation as the API, so an identical API request becomes a free cache hit.
Also records its 4,220 credits in the ledger so ledger totals reconcile with
FortyGuard's usage report. Idempotent.
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timezone

import httpx

from app.config import PROJECT_ROOT, get_settings
from app.integrations.fortyguard.models import HeatmapRequest
from app.storage.supabase import SupabaseStore

RESULT_FILE = PROJECT_ROOT / "evaluation/api/results/first_heatmap.json"
PARCEL_FILE = (PROJECT_ROOT / "evaluation/api/temperature-api-quickstart/data"
               / "parcel_diridon_san_jose_sample.geojson")


async def main() -> int:
    settings = get_settings()
    saved = json.loads(RESULT_FILE.read_text(encoding="utf-8"))
    request = HeatmapRequest(
        aoi=json.loads(PARCEL_FILE.read_text(encoding="utf-8")),
        date_time={"start_date": "2024-07-15", "start_time": "14:00", "filter_type": 1},
        granularity=100,
    )
    key = request.cache_key()
    paid_at = datetime.fromtimestamp(RESULT_FILE.stat().st_mtime, tz=timezone.utc).isoformat()

    async with httpx.AsyncClient(timeout=30) as http:
        store = SupabaseStore(http, settings)
        inserted = await store.insert("api_results", {
            "cache_key": key, "endpoint": "/v1/heatmap",
            "request_payload": request.to_payload(), "response": saved["result"],
            "activity_id": saved["activity_id"], "created_at": paid_at,
        }, upsert_on="cache_key")
        print("api_results:", "imported" if inserted else "already present", f"(cache_key {key[:12]}…)")

        existing = await store.select("credit_ledger", {
            "select": "id", "activity_id": f"eq.{saved['activity_id']}"})
        if existing:
            print("credit_ledger: already recorded")
        else:
            await store.insert("credit_ledger", {
                "endpoint": "/v1/heatmap", "activity_id": saved["activity_id"],
                "credits_estimated": settings.fortyguard_credits_heatmap,
                "status": "completed", "created_at": paid_at,
            })
            print(f"credit_ledger: recorded {settings.fortyguard_credits_heatmap} credits at {paid_at}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
