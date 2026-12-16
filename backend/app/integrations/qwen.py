"""Qwen chat client (Alibaba Cloud Model Studio, OpenAI-compatible endpoint).

Verified in Phase 1: `GET /models` lists `qwen4-35b-a3b`; `POST /chat/completions`
with a tool definition returns `finish_reason: tool_calls`. Called with HTTPX; the
API key never leaves the backend.
"""

from __future__ import annotations

from typing import Any

import httpx


class QwenError(RuntimeError):
    pass


class QwenClient:
    def __init__(self, http: httpx.AsyncClient, base_url: str, api_key: str, model: str) -> None:
        self._http = http
        self._url = f"{base_url.rstrip('/')}/chat/completions"
        self._headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        self.model = model

    async def chat(self, messages: list[dict], tools: list[dict] | None = None, *,
                   max_tokens: int = 900, temperature: float = 0.2) -> dict[str, Any]:
        """One completion. Returns {"message": {...}, "finish_reason": str, "usage": {...}}."""
        body: dict[str, Any] = {"model": self.model, "messages": messages, "max_tokens": max_tokens,
                                "temperature": temperature, "stream": False}
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
        try:
            resp = await self._http.post(self._url, headers=self._headers, json=body, timeout=90)
        except httpx.HTTPError as exc:
            raise QwenError(f"AI service unreachable ({type(exc).__name__})") from exc
        if resp.status_code >= 400:
            try:
                detail = resp.json().get("error", {}).get("message", "")
            except ValueError:
                detail = resp.text[:200]
            raise QwenError(f"AI service error (HTTP {resp.status_code}) {detail[:200]}")
        data = resp.json()
        choice = (data.get("choices") or [{}])[0]
        return {"message": choice.get("message") or {}, "finish_reason": choice.get("finish_reason"),
                "usage": data.get("usage")}
