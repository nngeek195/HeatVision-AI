"""Minimal FortyGuard MCP client (Streamable HTTP, JSON-RPC 2.0).

Verified live on 2026-12-16 (scripts/mcp_discover.py): server "FortyGuard" 4.0.11,
protocol 2025-06-18, endpoint https://tos-mcp.app.fortyguard.com/mcp, auth
`Authorization: Bearer <FORTYGUARD_API_KEY>`, no session header (stateless).

HeatVision only calls FREE, READ-ONLY tools through MCP. Paid tools are refused
here so they can never bypass the confirmation step and credit guard.
"""

from __future__ import annotations

import asyncio
import itertools
import json
from typing import Any

import httpx

MCP_ENDPOINT = "https://tos-mcp.app.fortyguard.com/mcp"
PROTOCOL_VERSION = "2025-06-18"
ALLOWED_TOOLS = {"credit_balance", "heatmap_read"}  # free / read-only per the live tool descriptions


class McpError(RuntimeError):
    pass


def _parse(resp: httpx.Response) -> dict:
    """A response may be plain JSON or a server-sent-event stream carrying JSON."""
    if "text/event-stream" in resp.headers.get("content-type", ""):
        for line in resp.text.splitlines():
            if line.startswith("data:") and line[5:].strip():
                return json.loads(line[5:].strip())
        return {}
    return resp.json() if resp.content else {}


class FortyGuardMcp:
    def __init__(self, http: httpx.AsyncClient, api_key: str, endpoint: str = MCP_ENDPOINT) -> None:
        self._http = http
        self._endpoint = endpoint
        self._headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
                         "Accept": "application/json, text/event-stream"}
        self._ids = itertools.count(1)
        self._initialised = False
        self._lock = asyncio.Lock()
        self.server_info: dict | None = None

    async def _rpc(self, method: str, params: dict | None = None, notify: bool = False) -> dict:
        body: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            body["params"] = params
        if not notify:
            body["id"] = next(self._ids)
        try:
            resp = await self._http.post(self._endpoint, headers=self._headers, json=body, timeout=30)
        except httpx.HTTPError as exc:
            raise McpError(f"MCP unreachable ({type(exc).__name__})") from exc
        if notify:
            return {}
        if resp.status_code >= 400:
            raise McpError(f"MCP HTTP {resp.status_code}")
        data = _parse(resp)
        if "error" in data:
            raise McpError(f"MCP error: {data['error'].get('message', data['error'])}")
        return data.get("result", {})

    async def _ensure_initialised(self) -> None:
        async with self._lock:
            if self._initialised:
                return
            result = await self._rpc("initialize", {
                "protocolVersion": PROTOCOL_VERSION, "capabilities": {},
                "clientInfo": {"name": "heatvision-ai", "version": "0.1"}})
            self.server_info = result.get("serverInfo")
            if result.get("protocolVersion"):
                self._headers["MCP-Protocol-Version"] = result["protocolVersion"]
            await self._rpc("notifications/initialized", notify=True)
            self._initialised = True

    async def call_tool(self, name: str, arguments: dict | None = None) -> Any:
        if name not in ALLOWED_TOOLS:
            raise McpError(f"Tool '{name}' is not allowed through HeatVision's MCP client (paid or not needed).")
        await self._ensure_initialised()
        result = await self._rpc("tools/call", {"name": name, "arguments": arguments or {}})
        if result.get("isError"):
            text = " ".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")
            raise McpError(f"Tool error: {text[:300]}")
        if "structuredContent" in result:
            return result["structuredContent"]
        texts = [c.get("text", "") for c in result.get("content", []) if c.get("type") == "text"]
        joined = "\n".join(texts)
        try:
            return json.loads(joined)
        except ValueError:
            return {"text": joined}

    async def credit_balance(self) -> Any:
        return await self.call_tool("credit_balance")

    async def heatmap_read(self, activity_id: str) -> Any:
        return await self.call_tool("heatmap_read", {"activity_id": activity_id})
