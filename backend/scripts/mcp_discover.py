"""Discover the FortyGuard MCP server's real tool catalogue (read-only; runs no tasks).

  .venv/bin/python -m scripts.mcp_discover          # from backend/

Protocol: MCP over Streamable HTTP (JSON-RPC 2.0). Endpoint and auth come from the
official docs (docs-api.fortyguard.com → MCP Quickstart / Authentication):
  https://tos-mcp.app.fortyguard.com/mcp   with   Authorization: Bearer <FORTYGUARD_API_KEY>
Steps: initialize → notifications/initialized → tools/list (paginated).
Writes evaluation/mcp/fortyguard_mcp_tools.json (no secrets).
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

import httpx

from app.config import PROJECT_ROOT, get_settings

ENDPOINT = "https://tos-mcp.app.fortyguard.com/mcp"
OUTPUT = PROJECT_ROOT / "evaluation" / "mcp" / "fortyguard_mcp_tools.json"
PROTOCOL_VERSION = "2025-06-18"


def parse(resp: httpx.Response) -> dict:
    """Responses may be plain JSON or a server-sent-events stream carrying JSON."""
    ctype = resp.headers.get("content-type", "")
    if "text/event-stream" in ctype:
        for line in resp.text.splitlines():
            if line.startswith("data:"):
                payload = line[5:].strip()
                if payload:
                    return json.loads(payload)
        return {}
    return resp.json() if resp.content else {}


def main() -> int:
    key = get_settings().fortyguard_api_key.get_secret_value()
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json",
               "Accept": "application/json, text/event-stream"}
    report: dict = {"run_at_utc": datetime.now(timezone.utc).isoformat(), "endpoint": ENDPOINT}
    with httpx.Client(timeout=30) as client:
        init = client.post(ENDPOINT, headers=headers, json={
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": PROTOCOL_VERSION, "capabilities": {},
                       "clientInfo": {"name": "heatvision-discovery", "version": "0.1"}}})
        report["initialize_http_status"] = init.status_code
        body = parse(init)
        report["initialize"] = body.get("result", body)
        session = init.headers.get("mcp-session-id")
        report["session_header_present"] = bool(session)
        if init.status_code != 200:
            report["error"] = init.text[:500]
            OUTPUT.parent.mkdir(parents=True, exist_ok=True)
            OUTPUT.write_text(json.dumps(report, indent=2))
            print(json.dumps(report, indent=2))
            return 1
        if session:
            headers["Mcp-Session-Id"] = session
        negotiated = (body.get("result") or {}).get("protocolVersion")
        if negotiated:
            headers["MCP-Protocol-Version"] = negotiated
        client.post(ENDPOINT, headers=headers, json={"jsonrpc": "2.0", "method": "notifications/initialized"})

        tools, cursor, page = [], None, 0
        while True:
            page += 1
            params = {"cursor": cursor} if cursor else {}
            resp = client.post(ENDPOINT, headers=headers,
                               json={"jsonrpc": "2.0", "id": 10 + page, "method": "tools/list", "params": params})
            data = parse(resp)
            result = data.get("result") or {}
            tools += result.get("tools", [])
            cursor = result.get("nextCursor")
            if not cursor or page > 10:
                report["tools_list_http_status"] = resp.status_code
                if "error" in data:
                    report["tools_list_error"] = data["error"]
                break
    report["tool_count"] = len(tools)
    report["tools"] = tools
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"initialize: HTTP {report['initialize_http_status']}, server: {report['initialize'].get('serverInfo')}")
    print(f"protocol: {report['initialize'].get('protocolVersion')}  session header: {report['session_header_present']}")
    print(f"tools ({len(tools)}):")
    for t in tools:
        props = (t.get("inputSchema") or {}).get("properties", {})
        req = (t.get("inputSchema") or {}).get("required", [])
        print(f"  - {t['name']}: {', '.join(f'{p}{'*' if p in req else ''}' for p in props)}")
        print(f"      {str(t.get('description', '')).strip()[:220]}")
    print(f"Saved to {OUTPUT.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
