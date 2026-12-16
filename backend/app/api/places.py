"""Place search (US only) for the map UI: GET /api/geocode?q=..."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse

from app.security import client_ip
from app.integrations.geocoding import GeocodingError
from app.services.rate_limit import RateLimited, SlidingWindowLimiter

router = APIRouter(prefix="/api", tags=["places"])
_per_ip = SlidingWindowLimiter(limit=30, window_s=60)  # protects the shared 1 req/s budget


@router.get("/geocode")
async def geocode(request: Request, q: str = Query(min_length=2, max_length=120)):
    geocoder = getattr(request.app.state, "geocoder", None)
    if geocoder is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Place search is not available.")
    query = " ".join(q.split())
    if len(query) < 2:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Query is too short.")
    try:
        _per_ip.check_and_record(client_ip(request))
    except RateLimited as exc:
        return JSONResponse(status_code=429, headers={"Retry-After": str(exc.retry_after_s)},
                            content={"error": "rate_limited", "detail": str(exc)})
    try:
        results = await geocoder.search(query)
    except GeocodingError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    return {"query": query, "results": results,
            "attribution": "Search data © OpenStreetMap contributors (Nominatim)"}
