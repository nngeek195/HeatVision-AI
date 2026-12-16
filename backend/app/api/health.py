"""Health endpoints. These never call paid external APIs."""

from __future__ import annotations

import time

import httpx
from fastapi import APIRouter, Response, status

from app.config import get_settings
from app.storage.supabase import check_supabase

router = APIRouter(prefix="/health", tags=["health"])
_ready_cache: dict = {"at": 0.0, "body": None, "code": 200}


@router.get("")
def liveness() -> dict:
    """The process is up."""
    settings = get_settings()
    return {"status": "ok", "service": settings.app_name, "version": settings.app_version}


@router.get("/ready")
async def readiness(response: Response) -> dict:
    """Configuration is complete and Supabase is reachable with the schema applied."""
    settings = get_settings()
    # Each check makes three Supabase requests; a short cache stops this public endpoint being
    # used to hammer the database.
    if _ready_cache["body"] is not None and time.monotonic() - _ready_cache["at"] < settings.readiness_cache_s:
        response.status_code = _ready_cache["code"]
        return _ready_cache["body"]
    missing = settings.missing_required()
    config_check = {"ok": not missing, "missing": missing}

    async with httpx.AsyncClient(timeout=10) as client:
        database_check = await check_supabase(client, settings)

    ready = config_check["ok"] and database_check["ok"]
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    body = {
        "status": "ready" if ready else "not_ready",
        "checks": {"config": config_check, "database": database_check},
    }
    _ready_cache.update(at=time.monotonic(), body=body, code=response.status_code or 200)
    return body
