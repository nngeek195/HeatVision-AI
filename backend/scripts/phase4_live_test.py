"""Phase 4 live tests through the running backend (spends credits; approved budget ≤ ~30,000).

  .venv/bin/python -m scripts.phase4_live_test STEP [STEP ...]     # from backend/

Steps (credits):
  env-phoenix          env_params at the Phoenix showcase centre             2,900
  env-houston-hot      env_params at Houston hotspot #1 (daily max)           2,900
  env-vegas-hot        env_params at Las Vegas hotspot #1 (daily average)     2,900
  exceedance-phoenix   Phoenix, 2025-07-01..31, hours above 40 °C            4,220
  persistence-phoenix  Phoenix, 2025-07-01..31, longest run above 40 °C      4,220
  range-phoenix        Phoenix, 2025-07-01..31, period temperatures (tcm)    4,220
  phoenix-2024         Phoenix, 2024-07-15 full day (for date comparison)    4,220

Results (statistics only) are merged into evaluation/api/results/phase4_live_tests.json.
"""

from __future__ import annotations

import json
import statistics
import sys
import time
from datetime import datetime, timezone

import httpx

from app.config import PROJECT_ROOT

BASE = "http://localhost:8010"
OUTPUT = PROJECT_ROOT / "evaluation/api/results/phase4_live_tests.json"
PERIOD = {"start_date": "2025-07-01", "end_date": "2025-07-31", "filter_type": 4}


def wait(client: httpx.Client, env: dict) -> dict:
    t0 = time.monotonic()
    while env["status"] not in ("completed", "failed"):
        time.sleep(3)
        env = {**env, **client.get(f"/api/jobs/{env['job_id']}?include_result=false").json()}
    env["_elapsed_s"] = round(time.monotonic() - t0, 1)
    return env


def showcase(client: httpx.Client) -> dict:
    return {a["id"]: a for a in client.get("/api/showcase").json()}


def run_env(client: httpx.Client, map_key: str, point: dict) -> dict:
    resp = client.post(f"/api/heatmap/{map_key}/environment?include_result=false", json=point)
    resp.raise_for_status()
    env = wait(client, resp.json())
    out = {"http_status": resp.status_code, "status": env["status"], "error": env.get("error"),
           "elapsed_s": env["_elapsed_s"], "cached": env["cached"], "anchor": resp.json().get("anchor")}
    if env["status"] == "completed":
        full = client.post(f"/api/heatmap/{map_key}/environment", json=point).json()  # cached now
        res = full["result"]
        loc = res["locations"][0]
        params = loc["parameters"]
        at = params.get("apparent_temperature_celsius") or []
        out.update({
            "metadata": {k: v for k, v in res["metadata"].items() if k != "timestamps"},
            "parameters_returned": sorted(params),
            "all_null_parameters": sorted(k for k, v in params.items()
                                          if isinstance(v, list) and all(x is None for x in v)),
            "apparent_temperature": {"min": min(at), "max": max(at), "hour_of_max": at.index(max(at))} if at else None,
            "relative_humidity_range": [min(params["relative_humidity_percent"]),
                                        max(params["relative_humidity_percent"])],
            "cloud_cover_range": [min(params["cloud_cover_octas"]), max(params["cloud_cover_octas"])],
            "air_quality_idx_range": [min(params["air_quality:idx"]), max(params["air_quality:idx"])],
            "solar_irradiance": loc.get("solar_irradiance", {}).get("clear_sky"),
        })
    return out


def run_area(client: httpx.Client, area: dict, body_extra: dict) -> dict:
    body = {"latitude": area["latitude"], "longitude": area["longitude"], "size_km": area["size_km"],
            **body_extra}
    resp = client.post("/api/heatmap/area", json=body)
    if resp.status_code not in (200, 202):
        return {"http_status": resp.status_code, "error": resp.text[:300]}
    env = wait(client, resp.json())
    out = {"http_status": resp.status_code, "status": env["status"], "error": env.get("error"),
           "elapsed_s": env["_elapsed_s"], "cache_key": env["cache_key"]}
    if env["status"] == "completed":
        compact = client.get(f"/api/heatmap/{env['cache_key']}/tiles").json()
        cols = list(zip(*[t[4:] for t in compact["tiles"]]))
        out.update({"n_tiles": compact["n_tiles"], "fields": compact["fields"], "units": compact["units"],
                    "stats": compact["stats"],
                    "field_ranges": {f: {"min": min(v for v in cols[i] if v is not None),
                                         "mean": round(statistics.fmean(v for v in cols[i] if v is not None), 3),
                                         "max": max(v for v in cols[i] if v is not None)}
                                     for i, f in enumerate(compact["fields"])}})
    return out


def main(steps: list[str]) -> int:
    report = json.loads(OUTPUT.read_text()) if OUTPUT.exists() else {"runs": {}}
    with httpx.Client(base_url=BASE, timeout=60) as client:
        areas = showcase(client)
        before = client.get("/api/credits").json()["credits_used"]
        for step in steps:
            print(f"--- {step}")
            if step == "env-phoenix":
                result = run_env(client, areas["phoenix"]["cache_key"],
                                 {"latitude": areas["phoenix"]["latitude"], "longitude": areas["phoenix"]["longitude"]})
            elif step in ("env-houston-hot", "env-vegas-hot"):
                city, field = ("houston", "max_temperature") if step == "env-houston-hot" else ("las-vegas", "average_temperature")
                key = areas[city]["cache_key"]
                hot = client.get(f"/api/heatmap/{key}/analysis?field={field}").json()["hotspots"][0]
                result = run_env(client, key, hot["centroid"])
                result["hotspot"] = {k: hot[k] for k in ("rank", "n_tiles", "mean", "difference_from_area_mean")}
            elif step == "exceedance-phoenix":
                result = run_area(client, areas["phoenix"], {"date_time": PERIOD, "analytic_type": "exceedance",
                                                            "threshold": 40, "direction": "above"})
            elif step == "persistence-phoenix":
                result = run_area(client, areas["phoenix"], {"date_time": PERIOD, "analytic_type": "persistence",
                                                            "threshold": 40, "direction": "above"})
            elif step == "range-phoenix":
                result = run_area(client, areas["phoenix"], {"date_time": PERIOD})
            elif step == "phoenix-2024":
                result = run_area(client, areas["phoenix"], {"date_time": {"start_date": "2024-07-15", "filter_type": 3}})
            else:
                print("unknown step"); continue
            print(json.dumps(result, indent=1)[:1500])
            report["runs"][step] = {"run_at_utc": datetime.now(timezone.utc).isoformat(), **result}
        time.sleep(2)
        after = client.get("/api/credits").json()["credits_used"]
    spent = after - before
    report.setdefault("credit_log", []).append({"steps": steps, "credits_spent": spent, "credits_used_after": after})
    OUTPUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"credits spent this run: {spent:,} (total used {after:,})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
