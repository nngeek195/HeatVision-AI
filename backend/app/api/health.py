"""Health endpoints. These never call paid external APIs."""

from __future__ import annotations

import httpx
from fastapi import APIRouter, Response, status

from app.config import get_settings
from app.storage.supabase import check_supabase

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
def liveness() -> dict:
    """The process is up."""
    settings = get_settings()
    return {"status": "ok", "service": settings.app_name, "version": settings.app_version}


@router.get("/ready")
async def readiness(response: Response) -> dict:
    """Configuration is complete and Supabase is reachable with the schema applied."""
    settings = get_settings()
    missing = settings.missing_required()
    config_check = {"ok": not missing, "missing": missing}

    async with httpx.AsyncClient(timeout=10) as client:
        database_check = await check_supabase(client, settings)

    ready = config_check["ok"] and database_check["ok"]
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "ready" if ready else "not_ready",
        "checks": {"config": config_check, "database": database_check},
    }
