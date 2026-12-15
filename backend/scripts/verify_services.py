"""Phase 1 verification of external services (manual, run on demand).

  .venv/bin/python -m scripts.verify_services            # from backend/

1. FortyGuard `POST /v1/system/fetch-api-key-usage` (same call as the official
   quickstart client) — plan tier and credit balance. Not listed as a charged call.
2. Qwen `GET /models` and one minimal chat completion with a tool definition,
   to confirm the endpoint, model id and tool-calling support.

A sanitised summary is written to evaluation/api/results/phase1_verification.json.
API keys are never printed or saved: any string equal to a configured secret is
replaced with "<redacted>".
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from app.config import PROJECT_ROOT, get_settings

OUTPUT = PROJECT_ROOT / "evaluation" / "api" / "results" / "phase1_verification.json"


def _redact(obj: Any, secrets: set[str]) -> Any:
    if isinstance(obj, dict):
        return {k: _redact(v, secrets) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_redact(v, secrets) for v in obj]
    if isinstance(obj, str) and any(s and s in obj for s in secrets):
        return "<redacted>"
    return obj


def check_fortyguard(client: httpx.Client) -> dict:
    s = get_settings()
    if not s.fortyguard_api_key:
        return {"ok": False, "error": "FORTYGUARD_API_KEY missing"}
    key = s.fortyguard_api_key.get_secret_value()
    started = time.perf_counter()
    resp = client.post(
        f"{s.fortyguard_base_url.rstrip('/')}/v1/system/fetch-api-key-usage",
        headers={"api-key": key, "Content-Type": "application/json"},
        json={"api_key": key},
    )
    result: dict[str, Any] = {
        "http_status": resp.status_code,
        "elapsed_s": round(time.perf_counter() - started, 2),
    }
    try:
        result["body"] = resp.json()
    except ValueError:
        result["body_text"] = resp.text[:300]
    result["ok"] = resp.is_success
    return result


def check_qwen(client: httpx.Client) -> dict:
    s = get_settings()
    if not (s.qwen_api_base and s.qwen_api_key and s.qwen_model_name):
        return {"ok": False, "error": "QWEN_API_BASE / QWEN_API_KEY / QWEN_MODEL_NAME missing"}
    base = s.qwen_api_base.rstrip("/")
    headers = {"Authorization": f"Bearer {s.qwen_api_key.get_secret_value()}"}
    out: dict[str, Any] = {"model_configured": s.qwen_model_name}

    # 1) Model listing
    resp = client.get(f"{base}/models", headers=headers)
    out["models_http_status"] = resp.status_code
    if resp.is_success:
        ids = sorted(m.get("id", "") for m in resp.json().get("data", []))
        out["models_count"] = len(ids)
        out["model_listed"] = s.qwen_model_name in ids
        out["similar_models"] = [i for i in ids if "qwen4" in i or "35b" in i][:20]
    else:
        out["models_error"] = resp.text[:300]

    # 2) Minimal completion that should trigger a tool call
    payload = {
        "model": s.qwen_model_name,
        "messages": [
            {"role": "user", "content": "What is the temperature at test point A? Use the tool."}
        ],
        "tools": [{
            "type": "function",
            "function": {
                "name": "get_point_temperature",
                "description": "Return the stored temperature for a named test point.",
                "parameters": {
                    "type": "object",
                    "properties": {"point": {"type": "string"}},
                    "required": ["point"],
                },
            },
        }],
        "max_tokens": 64,
        "stream": False,
    }
    started = time.perf_counter()
    resp = client.post(f"{base}/chat/completions", headers=headers, json=payload)
    out["chat_http_status"] = resp.status_code
    out["chat_elapsed_s"] = round(time.perf_counter() - started, 2)
    if resp.is_success:
        body = resp.json()
        choice = (body.get("choices") or [{}])[0]
        message = choice.get("message", {})
        out["chat_model_returned"] = body.get("model")
        out["finish_reason"] = choice.get("finish_reason")
        out["tool_calls"] = [
            {"name": tc.get("function", {}).get("name"),
             "arguments": tc.get("function", {}).get("arguments")}
            for tc in (message.get("tool_calls") or [])
        ]
        out["content_preview"] = (message.get("content") or "")[:200]
        out["usage"] = body.get("usage")
        out["ok"] = True
    else:
        out["chat_error"] = resp.text[:400]
        out["ok"] = False
    return out


def main() -> int:
    s = get_settings()
    secrets = {
        v.get_secret_value()
        for v in (s.fortyguard_api_key, s.qwen_api_key, s.supabase_secret_key)
        if v
    }
    report: dict[str, Any] = {"run_at_utc": datetime.now(timezone.utc).isoformat()}
    with httpx.Client(timeout=60) as client:
        for name, fn in (("fortyguard_usage", check_fortyguard), ("qwen", check_qwen)):
            try:
                report[name] = fn(client)
            except httpx.HTTPError as exc:
                report[name] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    report = _redact(report, secrets)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"\nSaved to {OUTPUT.relative_to(PROJECT_ROOT)}")
    return 0 if all(report[k].get("ok") for k in ("fortyguard_usage", "qwen")) else 1


if __name__ == "__main__":
    sys.exit(main())
