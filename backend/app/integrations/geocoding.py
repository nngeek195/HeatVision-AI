"""US place search through OpenStreetMap Nominatim.

Follows the Nominatim usage policy (operations.osmfoundation.org/policies/nominatim):
- at most 1 request per second for the whole backend (global lock + spacing),
- results cached (24 h) so repeated searches never hit the service again,
- an identifying User-Agent for the application (no personal data),
- attribution "© OpenStreetMap contributors" is shown in the UI.
Results are limited to the US (`countrycodes=us`) and re-checked against our US boxes.
"""

from __future__ import annotations

import asyncio
import time
from collections import OrderedDict
from typing import Any

import httpx

from app.integrations.fortyguard.models import in_us_box

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "HeatVision-AI/0.1 (urban temperature demo)"
MIN_INTERVAL_S = 1.0
CACHE_TTL_S = 24 * 3600
CACHE_MAX = 500


class GeocodingError(RuntimeError):
    pass


class Geocoder:
    def __init__(self, http: httpx.AsyncClient, url: str = NOMINATIM_URL) -> None:
        self._http = http
        self._url = url
        self._lock = asyncio.Lock()
        self._last_call = 0.0
        self._cache: OrderedDict[str, tuple[float, list[dict]]] = OrderedDict()

    async def search(self, query: str) -> list[dict[str, Any]]:
        key = " ".join(query.lower().split())
        hit = self._cache.get(key)
        if hit and time.monotonic() - hit[0] < CACHE_TTL_S:
            self._cache.move_to_end(key)
            return hit[1]

        async with self._lock:  # one request at a time, ≥1 s apart
            wait = MIN_INTERVAL_S - (time.monotonic() - self._last_call)
            if wait > 0:
                await asyncio.sleep(wait)
            try:
                resp = await self._http.get(
                    self._url,
                    params={"q": query, "format": "jsonv2", "countrycodes": "us",
                            "limit": "6", "addressdetails": "0"},
                    headers={"User-Agent": USER_AGENT, "Accept-Language": "en"},
                    timeout=10,
                )
            except httpx.HTTPError as exc:
                raise GeocodingError("Place search is unavailable right now.") from exc
            finally:
                self._last_call = time.monotonic()
        if not resp.is_success:
            raise GeocodingError(f"Place search failed (HTTP {resp.status_code}).")

        results = [r for r in (_parse(item) for item in resp.json()) if r]
        self._cache[key] = (time.monotonic(), results)
        while len(self._cache) > CACHE_MAX:
            self._cache.popitem(last=False)
        return results


def _parse(item: dict) -> dict[str, Any] | None:
    try:
        lat, lon = float(item["lat"]), float(item["lon"])
    except (KeyError, TypeError, ValueError):
        return None
    if in_us_box(lon, lat) is None:
        return None
    bbox = None
    if isinstance(item.get("boundingbox"), list) and len(item["boundingbox"]) == 4:
        s, n, w, e = (float(v) for v in item["boundingbox"])
        bbox = [w, s, e, n]
    return {
        "name": item.get("name") or item.get("display_name", "").split(",")[0],
        "display_name": item.get("display_name"),
        "latitude": lat,
        "longitude": lon,
        "bbox": bbox,
        "kind": item.get("type") or item.get("category"),
    }
