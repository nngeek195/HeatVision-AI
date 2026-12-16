"""AI assistant endpoint (Phase 5): POST /api/chat.

The browser sends the visible conversation (no server-side storage) plus the current UI
state; the backend runs the grounded tool loop and returns the reply and UI actions.
"""

from __future__ import annotations

import logging
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.security import client_ip
from app.integrations.qwen import QwenError
from app.services.rate_limit import RateLimited, SlidingWindowLimiter
from app.storage.supabase import SupabaseError

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["assistant"])
_limit = SlidingWindowLimiter(limit=20, window_s=600)  # 20 messages / 10 min / IP


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    messages: list[ChatMessage] = Field(min_length=1, max_length=12)
    context: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def _last_is_user(self):
        if self.messages[-1].role != "user":
            raise ValueError("the last message must be from the user")
        return self


def _clean_context(ctx: dict) -> dict:
    """Keep only the expected, small UI-state fields."""
    out: dict = {"unit": "C" if ctx.get("unit") == "C" else "F"}
    m = ctx.get("map")
    if isinstance(m, dict) and isinstance(m.get("cache_key"), str) and len(m["cache_key"]) == 64:
        out["map"] = {"cache_key": m["cache_key"], "label": str(m.get("label", ""))[:120],
                      "date_time": m.get("date_time") if isinstance(m.get("date_time"), dict) else None,
                      "size_km": m.get("size_km") if m.get("size_km") in (4, 8, 10) else None}
    s = ctx.get("selection")
    if isinstance(s, dict) and all(isinstance(s.get(k), (int, float)) for k in ("latitude", "longitude")):
        out["selection"] = {"latitude": float(s["latitude"]), "longitude": float(s["longitude"]),
                            "label": str(s.get("label", ""))[:120]}
    return out


@router.post("/chat")
async def chat(body: ChatRequest, request: Request):
    assistant = getattr(request.app.state, "assistant", None)
    if assistant is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The assistant is not available.")
    try:
        _limit.check_and_record(client_ip(request))
    except RateLimited as exc:
        return JSONResponse(status_code=429, headers={"Retry-After": str(exc.retry_after_s)},
                            content={"error": "rate_limited", "detail": str(exc)})
    try:
        return await assistant.chat([m.model_dump() for m in body.messages], _clean_context(body.context))
    except QwenError as exc:
        # Provider details (billing, quota, keys) stay in the server log, not in the browser.
        log.warning("AI model request failed: %s", exc)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY,
                            "The AI assistant is temporarily unavailable. Maps, analysis and reports still work.") from exc
    except SupabaseError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Storage is unavailable.") from exc
