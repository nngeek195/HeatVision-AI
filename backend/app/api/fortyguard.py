"""FortyGuard data endpoints.

POST /api/heatmap                  -> 200 with result if cached, else 202 with a job to poll
POST /api/heatmap/area             -> same, for a grid-snapped square around a point;
                                      ?dry_run=true only reports cached / cost (free)
GET  /api/heatmap/{cache_key}/tiles -> compact tile grid of a stored heatmap (free)
GET  /api/showcase                 -> curated pre-generated areas and whether they are cached
POST /api/environment              -> environmental parameters at a point
GET  /api/jobs/{job_id}            -> job status, and the result once completed
GET  /api/credits                  -> plan and credit balance (no subscription identifiers)

`include_result=false` omits the full FortyGuard result (a summary is always included).

Raw-data restrictions (Phase 6, owner decision 2026-12-16; FortyGuard terms forbid a public
pass-through API or bulk redistribution):
- POST /api/heatmap and POST /api/environment (arbitrary polygon / temperature) answer 404
  unless RAW_API_ENABLED=true (off by default; for development scripts only).
- Raw FortyGuard *heatmap* responses are never returned by job or area routes (summary only);
  the map uses the compact tile route, which is rate-limited per IP. Environmental results
  (one point's hourly series, shown in the Conditions charts) are still returned.
"""

from __future__ import annotations

import re
import uuid

from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.security import client_ip
from app.integrations.fortyguard.client import FortyGuardError
from app.data.showcase import SHOWCASE_AREAS, SHOWCASE_DATE, SHOWCASE_SIZE_KM
from app.integrations.fortyguard.models import EnvironmentRequest, HeatmapRequest
from app.services.areas import AreaHeatmapRequest
from app.services.credit_guard import BudgetExceeded, CreditGuard
from app.services.jobs import JobService
from app.services.rate_limit import RateLimited, SlidingWindowLimiter
from app.services.tiles import COMPACT_CACHE, compact_heatmap
from app.storage.supabase import SupabaseError

router = APIRouter(prefix="/api", tags=["fortyguard"])
# Raw pass-through routes: only registered when RAW_API_ENABLED=true (see main.create_app),
# so in production they do not exist at all (404, absent from the API schema).
raw_router = APIRouter(prefix="/api", tags=["fortyguard-raw"])
_CACHE_KEY_RE = re.compile(r"^[0-9a-f]{64}$")
_compact_cache = COMPACT_CACHE
_tiles_limit = SlidingWindowLimiter(limit=60, window_s=600)  # map views; blocks bulk scraping


def _raw_enabled(request: Request) -> bool:
    return bool(getattr(request.app.state, "raw_api_enabled", False))


def _public(request: Request, envelope):
    """Withhold raw FortyGuard heatmap responses unless raw mode is on (summary stays)."""
    if isinstance(envelope, dict) and envelope.get("endpoint") == "/v1/heatmap" and not _raw_enabled(request):
        envelope["result"] = None
    return envelope


def _services(request: Request) -> tuple[JobService, CreditGuard]:
    jobs = getattr(request.app.state, "jobs", None)
    guard = getattr(request.app.state, "credit_guard", None)
    if jobs is None or guard is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Data services are not configured (check /health/ready).",
        )
    return jobs, guard


async def _submit(request: Request, response: Response, endpoint: str, payload: dict, key: str,
                  include_result: bool = True):
    jobs, _ = _services(request)
    client_id = client_ip(request)
    try:
        envelope = await jobs.request(endpoint, payload, key, client_id,
                                      include_result=include_result)
    except BudgetExceeded as exc:
        return JSONResponse(status_code=429, content={"error": exc.code, "detail": exc.reason})
    except RateLimited as exc:
        return JSONResponse(
            status_code=429,
            headers={"Retry-After": str(exc.retry_after_s)},
            content={"error": "rate_limited", "detail": str(exc)},
        )
    except SupabaseError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Storage is unavailable.") from exc
    if envelope["status"] != "completed":
        response.status_code = status.HTTP_202_ACCEPTED
    return _public(request, envelope)


@raw_router.post("/heatmap")
async def create_heatmap(body: HeatmapRequest, request: Request, response: Response,
                         include_result: bool = True):
    """Temperature tiles over a US polygon (FortyGuard `POST /v1/heatmap`). Development only."""
    return await _submit(request, response, "/v1/heatmap", body.to_payload(), body.cache_key(),
                         include_result)


@router.post("/heatmap/area")
async def area_heatmap(body: AreaHeatmapRequest, request: Request, response: Response,
                       dry_run: bool = False, include_result: bool = False):
    """Temperature map for a grid-snapped square around a point (what the map UI uses)."""
    try:
        heatmap = body.to_heatmap_request()
    except ValidationError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            exc.errors()[0]["msg"].removeprefix("Value error, ")) from exc
    key = heatmap.cache_key()
    if dry_run:
        jobs, guard = _services(request)
        try:
            state = await jobs.lookup(key)
            spent = await guard.spent_today()
        except SupabaseError as exc:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Storage is unavailable.") from exc
        cost = 0 if state["cached"] or state["running_job_id"] else guard.cost_of("/v1/heatmap")
        cap = guard.daily_cap
        return {
            "cache_key": key, **state,
            "estimated_credits": cost,
            "aoi": heatmap.aoi, "area_km2": round(heatmap.area_km2, 2),
            "granularity_m": heatmap.granularity,
            "daily_budget": {"spent_today_estimated": spent, "daily_cap": cap,
                             "within_cap": guard.within_daily_cap(spent, cost)},
        }
    return await _submit(request, response, "/v1/heatmap", heatmap.to_payload(), key,
                         include_result)


async def load_compact(request: Request, cache_key: str) -> dict:
    """Compact form of a stored heatmap (in-memory LRU, then Supabase). Never calls FortyGuard."""
    if not _CACHE_KEY_RE.match(cache_key):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Invalid cache key.")
    compact = _compact_cache.get(cache_key)
    if compact is None:
        jobs, _ = _services(request)
        try:
            row = await jobs.result_row(cache_key)
        except SupabaseError as exc:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Storage is unavailable.") from exc
        if row is None or row["endpoint"] != "/v1/heatmap":
            raise HTTPException(status.HTTP_404_NOT_FOUND, "No stored heatmap for this key.")
        compact = compact_heatmap(row)
        _compact_cache.put(cache_key, compact)
    return compact


@router.get("/heatmap/{cache_key}/tiles")
async def heatmap_tiles(cache_key: str, request: Request):
    """Compact tile grid of a stored heatmap. Free: served from our cache only."""
    try:
        _tiles_limit.check_and_record(client_ip(request))
    except RateLimited as exc:
        return JSONResponse(status_code=429, headers={"Retry-After": str(exc.retry_after_s)},
                            content={"error": "rate_limited", "detail": str(exc)})
    return await load_compact(request, cache_key)


@router.get("/showcase")
async def showcase(request: Request):
    """Curated areas (same date) and whether each is already generated."""
    areas = []
    for area in SHOWCASE_AREAS:
        req = AreaHeatmapRequest(latitude=area["latitude"], longitude=area["longitude"],
                                 size_km=SHOWCASE_SIZE_KM,
                                 date_time={"start_date": SHOWCASE_DATE, "filter_type": 3})
        areas.append({**area, "size_km": SHOWCASE_SIZE_KM, "date": SHOWCASE_DATE,
                      "cache_key": req.to_heatmap_request().cache_key()})
    jobs, _ = _services(request)
    try:
        cached = await jobs.cached_keys([a["cache_key"] for a in areas])
    except SupabaseError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Storage is unavailable.") from exc
    return [{**a, "cached": a["cache_key"] in cached} for a in areas]


@raw_router.post("/environment")
async def environmental_parameters(body: EnvironmentRequest, request: Request, response: Response,
                                   include_result: bool = True):
    """Environmental parameters at a US point (FortyGuard `POST /v1/env_params`). Development only."""
    return await _submit(request, response, "/v1/env_params", body.to_payload(), body.cache_key(),
                         include_result)


@router.get("/jobs/{job_id}")
async def get_job(job_id: uuid.UUID, request: Request, include_result: bool = True):
    jobs, _ = _services(request)
    try:
        envelope = await jobs.get(str(job_id), include_result=include_result)
    except SupabaseError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Storage is unavailable.") from exc
    if envelope is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found.")
    return _public(request, envelope)


@router.get("/credits")
async def credits(request: Request):
    _, guard = _services(request)
    try:
        return await guard.summary()
    except FortyGuardError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not reach FortyGuard.") from exc
    except SupabaseError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Storage is unavailable.") from exc
