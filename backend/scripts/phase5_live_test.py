"""Phase 5 live tests through the running backend (approved budget ≤ ~22,000 credits).

  .venv/bin/python -m scripts.phase5_live_test STEP [STEP ...]     # from backend/

Steps (credits):
  over-time-phoenix   "Heat Over Time" report for the Phoenix showcase, target 2025-07-15,
                      3 days before (2025-07-12/13/14 maps are fetched if missing)   ≤ 12,660
  reports-free        overview + hotspot_brief reports of the saved Phoenix map          0
  mcp-free            FortyGuard MCP credit_balance (free, read-only)                    0

Results are merged into evaluation/api/results/phase5_live_tests.json.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from datetime import datetime, timezone

import httpx

from app.config import PROJECT_ROOT, get_settings
from app.integrations.fortyguard_mcp import FortyGuardMcp

BASE = "http://localhost:8010"
OUTPUT = PROJECT_ROOT / "evaluation/api/results/phase5_live_tests.json"
PHOENIX = {"latitude": 33.4484, "longitude": -112.074, "size_km": 8}
PHOENIX_KEY = "67f291147e0e9f429c4dfed6b7fc3c13d5b44e7334b31cf0ff1f4689333d071f"


def wait(client: httpx.Client, env: dict) -> dict:
    t0 = time.monotonic()
    while env["status"] not in ("completed", "failed"):
        time.sleep(3)
        env = {**env, **client.get(f"/api/jobs/{env['job_id']}?include_result=false").json()}
    env["_elapsed_s"] = round(time.monotonic() - t0, 1)
    return env


def credits(client: httpx.Client) -> int | None:
    return client.get("/api/credits").json().get("credits_remaining")


def over_time_phoenix(client: httpx.Client) -> dict:
    params = {"template": "over_time", "label": "Phoenix, AZ", "unit": "F", "target_date": "2025-07-15",
              "days_before": 3, "days_after": 0, **PHOENIX}
    before = credits(client)
    plan = client.post("/api/reports/prepare", json=params).json()
    fetched = []
    for item in plan["missing_required"]:
        env = client.post(item["endpoint"], json=item["body"]).json()
        env = wait(client, env) if env.get("job_id") else env
        fetched.append({"date": item.get("date"), "status": env["status"], "error": env.get("error"),
                        "cache_key": env.get("cache_key"), "elapsed_s": env.get("_elapsed_s"),
                        "summary": env.get("summary")})
        print(f"  {item.get('date')}: {env['status']} {env.get('error') or ''}")
    t0 = time.monotonic()
    gen = client.post("/api/reports/generate", json=params)
    report = gen.json()
    pdf = client.get(report["url"]) if gen.status_code == 200 else None
    return {"plan": {k: plan[k] for k in ("ready", "estimated_credits", "notes")},
            "missing_dates": [m.get("date") for m in plan["missing_required"]], "fetched": fetched,
            "generate_status": gen.status_code, "generate_s": round(time.monotonic() - t0, 1),
            "report": {k: report.get(k) for k in ("report_id", "title", "pages", "size_kb")},
            "pdf_ok": bool(pdf and pdf.status_code == 200 and pdf.content.startswith(b"%PDF")),
            "credits_before": before, "credits_after": credits(client)}


def reports_free(client: httpx.Client) -> dict:
    out = {}
    for template in ("overview", "hotspot_brief"):
        t0 = time.monotonic()
        r = client.post("/api/reports/generate", json={"template": template, "cache_key": PHOENIX_KEY,
                                                       "label": "Phoenix, AZ", "unit": "F",
                                                       "latitude": PHOENIX["latitude"],
                                                       "longitude": PHOENIX["longitude"]})
        body = r.json()
        out[template] = {"status": r.status_code, "seconds": round(time.monotonic() - t0, 1),
                         **{k: body.get(k) for k in ("report_id", "title", "pages", "size_kb")}}
    return out


def mcp_free(_: httpx.Client) -> dict:
    async def run():
        async with httpx.AsyncClient() as http:
            mcp = FortyGuardMcp(http, get_settings().fortyguard_api_key.get_secret_value())
            return {"credit_balance": await mcp.credit_balance(), "server_info": mcp.server_info}
    return asyncio.run(run())


STEPS = {"over-time-phoenix": over_time_phoenix, "reports-free": reports_free, "mcp-free": mcp_free}


def main(steps: list[str]) -> None:
    results = json.loads(OUTPUT.read_text()) if OUTPUT.exists() else {}
    with httpx.Client(base_url=BASE, timeout=120) as client:
        for step in steps:
            print(f"== {step}")
            results[step] = {"run_at_utc": datetime.now(timezone.utc).isoformat(), **STEPS[step](client)}
            print(json.dumps(results[step], indent=2, default=str)[:1500])
    OUTPUT.write_text(json.dumps(results, indent=2, default=str))


if __name__ == "__main__":
    unknown = [s for s in sys.argv[1:] if s not in STEPS]
    if not sys.argv[1:] or unknown:
        sys.exit(f"usage: phase5_live_test STEP...  (steps: {', '.join(STEPS)})")
    main(sys.argv[1:])
