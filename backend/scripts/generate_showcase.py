"""Generate the curated showcase heatmaps through the running backend (spends credits).

  .venv/bin/python -m scripts.generate_showcase [http://localhost:8010]   # from backend/

Approved Phase 3 budget: 5 maps × 4,220 credits = 21,100. Areas already cached
are skipped (free). Writes a statistics-only summary to
evaluation/api/results/phase3_showcase.json.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone

import httpx

from app.config import PROJECT_ROOT

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8010"
OUTPUT = PROJECT_ROOT / "evaluation/api/results/phase3_showcase.json"


def main() -> int:
    report: dict = {"run_at_utc": datetime.now(timezone.utc).isoformat(), "areas": {}}
    with httpx.Client(base_url=BASE, timeout=60) as client:
        before = client.get("/api/credits").json()["credits_used"]
        areas = client.get("/api/showcase").json()
        started: dict[str, dict] = {}
        for area in areas:
            if area["cached"]:
                print(f"{area['city']}: already cached (free)")
                continue
            body = {"latitude": area["latitude"], "longitude": area["longitude"],
                    "size_km": area["size_km"],
                    "date_time": {"start_date": area["date"], "filter_type": 3}}
            resp = client.post("/api/heatmap/area", json=body)
            print(f"{area['city']}: HTTP {resp.status_code}")
            if resp.status_code not in (200, 202):
                print("   ", resp.text[:300])
                report["areas"][area["id"]] = {"error": resp.text[:300]}
                continue
            started[area["id"]] = {**resp.json(), "_t0": time.monotonic(), "_area": area}

        pending = dict(started)
        while pending:
            time.sleep(4)
            for area_id, env in list(pending.items()):
                job = client.get(f"/api/jobs/{env['job_id']}?include_result=false").json()
                if job["status"] in ("completed", "failed"):
                    elapsed = round(time.monotonic() - env["_t0"], 1)
                    area = env["_area"]
                    print(f"  {area['city']}: {job['status']} in {elapsed}s {job['error'] or ''}")
                    entry = {"city": area["city"], "status": job["status"], "error": job["error"],
                             "elapsed_s": elapsed, "cache_key": job["cache_key"]}
                    if job["status"] == "completed":
                        tiles = client.get(f"/api/heatmap/{job['cache_key']}/tiles")
                        compact = tiles.json()
                        cols = list(zip(*[t[4:] for t in compact["tiles"]]))
                        def rng(i):
                            vals = [v for v in cols[i] if v is not None]
                            return {"min": min(vals), "max": max(vals),
                                    "mean": round(sum(vals) / len(vals), 2)} if vals else None
                        entry.update({
                            "n_tiles": compact["n_tiles"],
                            "compact_kib": round(len(tiles.content) / 1024, 1),
                            "temperature_stats": compact["stats"].get("temperature_stats"),
                            "tile_average_temperature": rng(0),
                            "tile_min_temperature": rng(1),
                            "tile_max_temperature": rng(2),
                            "null_values": sum(v is None for t in compact["tiles"] for v in t[4:]),
                        })
                    report["areas"][area_id] = entry
                    del pending[area_id]

        time.sleep(2)
        after = client.get("/api/credits").json()["credits_used"]
    report["credits_spent"] = after - before
    OUTPUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"credits spent: {after - before:,}\nSaved summary to {OUTPUT.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
