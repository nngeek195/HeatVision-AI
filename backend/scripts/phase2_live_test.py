"""Phase 2 live test through the running HeatVision backend (spends FortyGuard credits).

  .venv/bin/python -m scripts.phase2_live_test [http://localhost:8010]   # from backend/

Approved budget: at most 4 heatmaps + 1 env_params (~19,800 credits). Plan:
  A. heatmap, Phoenix downtown ~4 km², 2025-07-15, single day (filter_type 3)  4,220
  B. same area, single hour 03:00 (filter_type 1)                              4,220
  C. same area, single hour 15:00 (filter_type 1)                              4,220
  D. repeat A                                                       expected 0 (cache)
  E. env_params at the area centre, single day, temperature = A's mean daily max  2,900
Timezone test: Phoenix (Arizona) is UTC-7 all year, no DST. If start_time is local,
15:00 should be near the daily maximum and 03:00 near the minimum. If it is UTC,
03:00 UTC = 20:00 local (still hot) and 15:00 UTC = 08:00 local (cooler), so the
order flips.

Writes a summary (statistics only, not the full tile data) to
evaluation/api/results/phase2_live_tests.json.
"""

from __future__ import annotations

import json
import statistics
import sys
import time
from datetime import datetime, timezone

import httpx

from app.config import PROJECT_ROOT

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8010"
OUTPUT = PROJECT_ROOT / "evaluation/api/results/phase2_live_tests.json"

# ~2 km x 2 km around downtown Phoenix (33.4484, -112.0740)
LON0, LON1, LAT0, LAT1 = -112.084765, -112.063235, 33.439356, 33.457444
AOI = {"type": "Polygon", "coordinates": [[[LON0, LAT0], [LON1, LAT0], [LON1, LAT1], [LON0, LAT1],
                                           [LON0, LAT0]]]}
DAY = "2025-07-15"


def wait(client: httpx.Client, envelope: dict, label: str) -> dict:
    started = time.monotonic()
    while envelope["status"] not in ("completed", "failed"):
        time.sleep(3)
        envelope = client.get(f"/api/jobs/{envelope['job_id']}").json()
    print(f"  {label}: {envelope['status']} in {time.monotonic() - started:.0f}s"
          f"{' (cached)' if envelope['cached'] else ''}{' — ' + envelope['error'] if envelope['error'] else ''}")
    envelope["_elapsed_s"] = round(time.monotonic() - started, 1)
    return envelope


def post(client: httpx.Client, path: str, body: dict, label: str) -> dict:
    resp = client.post(path, json=body)
    print(f"{label}: HTTP {resp.status_code}")
    if resp.status_code not in (200, 202):
        print("  ", resp.text[:300])
        resp.raise_for_status()
    envelope = wait(client, resp.json(), label)
    envelope["_http_status"] = resp.status_code
    return envelope


def heatmap_summary(env: dict) -> dict:
    result = env.get("result") or {}
    feats = result.get("map_data", {}).get("features", [])
    props = [f["properties"] for f in feats]
    def col(name):
        vals = [p[name] for p in props if isinstance(p.get(name), (int, float))]
        return {"min": min(vals), "mean": round(statistics.fmean(vals), 3), "max": max(vals)} if vals else None
    return {
        "http_status": env["_http_status"], "status": env["status"], "cached": env["cached"],
        "elapsed_s": env["_elapsed_s"], "activity_id_present": bool(env.get("activity_id")),
        "error": env.get("error"),
        "n_tiles": len(feats),
        "tile_property_keys": sorted(props[0]) if props else [],
        "stats_data_keys": sorted(result.get("stats_data", {})),
        "temperature_stats": result.get("stats_data", {}).get("temperature_stats"),
        "tile_average_temperature": col("average_temperature"),
        "tile_min_temperature": col("min_temperature"),
        "tile_max_temperature": col("max_temperature"),
    }


def credits(client: httpx.Client) -> dict:
    body = client.get("/api/credits").json()
    return {k: body.get(k) for k in ("plan_type", "credits_used", "credits_remaining",
                                     "credits_by_product", "spent_today_estimated", "fetched_at")}


def main() -> int:
    report: dict = {"run_at_utc": datetime.now(timezone.utc).isoformat(), "aoi_bbox":
                    [LON0, LAT0, LON1, LAT1], "date": DAY, "steps": {}}
    with httpx.Client(base_url=BASE, timeout=60) as client:
        report["credits_before"] = credits(client)
        print("credits before:", report["credits_before"])

        steps = report["steps"]
        a = post(client, "/api/heatmap", {"aoi": AOI, "date_time": {"start_date": DAY, "filter_type": 3}},
                 "A heatmap single day")
        steps["A_heatmap_day"] = heatmap_summary(a)
        b = post(client, "/api/heatmap", {"aoi": AOI, "date_time": {"start_date": DAY, "filter_type": 1,
                 "start_time": "03:00"}}, "B heatmap 03:00")
        steps["B_heatmap_0300"] = heatmap_summary(b)
        c = post(client, "/api/heatmap", {"aoi": AOI, "date_time": {"start_date": DAY, "filter_type": 1,
                 "start_time": "15:00"}}, "C heatmap 15:00")
        steps["C_heatmap_1500"] = heatmap_summary(c)
        d = post(client, "/api/heatmap", {"aoi": AOI, "date_time": {"start_date": DAY, "filter_type": 3}},
                 "D repeat of A")
        steps["D_repeat_A"] = heatmap_summary(d)

        anchor = (steps["A_heatmap_day"].get("tile_max_temperature") or {}).get("mean")
        if anchor is not None:
            e = post(client, "/api/environment", {
                "latitude": round((LAT0 + LAT1) / 2, 6), "longitude": round((LON0 + LON1) / 2, 6),
                "temperature": anchor, "date_time": {"start_date": DAY, "filter_type": 3}},
                "E env_params single day")
            res = e.get("result") or {}
            loc = (res.get("locations") or [{}])[0]
            params = loc.get("parameters", {})
            steps["E_env_params_day"] = {
                "http_status": e["_http_status"], "status": e["status"], "cached": e["cached"],
                "elapsed_s": e["_elapsed_s"], "error": e.get("error"),
                "temperature_anchor_c": anchor,
                "metadata": {k: v for k, v in res.get("metadata", {}).items() if k != "timestamps"},
                "first_last_timestamp": [res.get("metadata", {}).get("timestamps", [None])[0],
                                         res.get("metadata", {}).get("timestamps", [None])[-1]],
                "location": {k: loc.get(k) for k in ("lat", "lon", "elevation", "temperature")},
                "parameter_names": sorted(params),
                "null_parameters": sorted(k for k, v in params.items()
                                          if isinstance(v, list) and all(x is None for x in v)),
                "apparent_temperature_c_by_hour": params.get("apparent_temperature_celsius"),
                "heat_index_c_by_hour": params.get("heat_index_celsius"),
                "relative_humidity_by_hour": params.get("relative_humidity_percent"),
                "solar_irradiance": loc.get("solar_irradiance"),
            }

        time.sleep(2)
        report["credits_after"] = credits(client)
        print("credits after:", report["credits_after"])

    used = (report["credits_after"]["credits_used"] or 0) - (report["credits_before"]["credits_used"] or 0)
    report["credits_spent_this_run"] = used
    OUTPUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"credits spent this run: {used:,}\nSaved summary to {OUTPUT.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
