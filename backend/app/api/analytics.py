"""Phase 4 analytics endpoints.

GET  /api/heatmap/{cache_key}/analysis?field=   hot/cool spots + data-boundary flags (derived, free)
POST /api/heatmap/{cache_key}/environment       FortyGuard env_params at a map tile (2,900 credits;
                                                ?dry_run=true is free). The reference temperature
                                                is the tile's measured daily maximum.
GET  /api/heatmap/{cache_key}/related           other saved maps of the same area (free)
GET  /api/compare?a=&b=&field=                  change between two saved maps of one area (derived, free)
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.api.fortyguard import _services, _submit, load_compact
from app.services.environment import anchor_for, env_request_for
from app.services import analysis
from app.services.tiles import LRUCache
from app.storage.supabase import SupabaseError

router = APIRouter(prefix="/api", tags=["analytics"])
_analysis_cache = LRUCache(max_items=64)


@router.get("/heatmap/{cache_key}/analysis")
async def heatmap_analysis(cache_key: str, request: Request, field: str = "average_temperature"):
    compact = await load_compact(request, cache_key)
    if field not in compact["fields"]:
        field = compact["fields"][0]
    key = f"{cache_key}:{field}"
    result = _analysis_cache.get(key)
    if result is None:
        try:
            result = analysis.analyse(compact, field)
        except ValueError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
        _analysis_cache.put(key, result)
    return result


class MapPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


@router.post("/heatmap/{cache_key}/environment")
async def environment_at_tile(cache_key: str, point: MapPoint, request: Request, response: Response,
                              dry_run: bool = False, include_result: bool = True):
    compact = await load_compact(request, cache_key)
    try:
        anchor = anchor_for(compact, point.latitude, point.longitude)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    try:
        env = env_request_for(anchor)
    except ValidationError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            exc.errors()[0]["msg"].removeprefix("Value error, ")) from exc
    key = env.cache_key()
    if dry_run:
        jobs, guard = _services(request)
        try:
            state = await jobs.lookup(key)
            spent = await guard.spent_today()
        except SupabaseError as exc:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Storage is unavailable.") from exc
        cost = 0 if state["cached"] or state["running_job_id"] else guard.cost_of("/v1/env_params")
        return {"cache_key": key, **state, "estimated_credits": cost, "anchor": anchor,
                "daily_budget": {"spent_today_estimated": spent, "daily_cap": guard.daily_cap,
                                 "within_cap": guard.within_daily_cap(spent, cost)}}
    envelope = await _submit(request, response, "/v1/env_params", env.to_payload(), key, include_result)
    if isinstance(envelope, dict):
        envelope["anchor"] = anchor
    return envelope


@router.get("/heatmap/{cache_key}/related")
async def related_maps(cache_key: str, request: Request):
    compact = await load_compact(request, cache_key)
    jobs, _ = _services(request)
    try:
        rows = await jobs.heatmap_requests()
    except SupabaseError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Storage is unavailable.") from exc
    out = []
    for row in rows:
        payload = row["request_payload"] or {}
        if row["cache_key"] == cache_key or payload.get("polygon_aoi") != compact["aoi"]:
            continue
        out.append({"cache_key": row["cache_key"], "stored_at": row["created_at"],
                    "date_time": payload.get("date_time"),
                    "analytic_type": payload.get("analytic_type", "tcm"),
                    "threshold": payload.get("threshold"), "direction": payload.get("direction")})
    return out


@router.get("/compare")
async def compare_maps(a: str, b: str, request: Request, field: str = "average_temperature"):
    first, second = await load_compact(request, a), await load_compact(request, b)
    try:
        return analysis.compare(first, second, field)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
