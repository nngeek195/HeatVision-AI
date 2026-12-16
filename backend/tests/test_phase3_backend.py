import asyncio
import json

import httpx
import pytest
from pydantic import ValidationError

from app.integrations.fortyguard.models import ring_area_km2
from app.integrations.geocoding import Geocoder, GeocodingError
from app.services.areas import AreaHeatmapRequest, snapped_square
from app.services.tiles import LRUCache, compact_heatmap
from tests.fakes import HEATMAP_RESULT
from tests.test_api import api  # noqa: F401  (fixture)

DT = {"start_date": "2025-07-15", "filter_type": 3}


# ------------------------------------------------------------- snapping


@pytest.mark.parametrize("size", [4, 8, 10])
def test_snapped_square_has_requested_size(size):
    ring = snapped_square(33.4484, -112.074, size)
    assert ring[0] == ring[-1]
    assert ring_area_km2(ring) == pytest.approx(size * size, rel=0.01)


def test_nearby_points_share_the_same_square_and_cache_key():
    a = AreaHeatmapRequest(latitude=33.4484, longitude=-112.0740, size_km=8, date_time=DT)
    b = AreaHeatmapRequest(latitude=33.4490, longitude=-112.0735, size_km=8, date_time=DT)  # ~80 m away
    far = AreaHeatmapRequest(latitude=33.50, longitude=-112.074, size_km=8, date_time=DT)
    key = lambda r: r.to_heatmap_request().cache_key()  # noqa: E731
    assert key(a) == key(b)
    assert key(a) != key(far)


def test_square_leaving_the_us_is_rejected():
    with pytest.raises(ValidationError, match="United States"):
        AreaHeatmapRequest(latitude=49.35, longitude=-95.0, size_km=10, date_time=DT).to_heatmap_request()


def test_size_must_be_a_supported_option():
    with pytest.raises(ValidationError):
        AreaHeatmapRequest(latitude=33.4, longitude=-112.0, size_km=20, date_time=DT)


# --------------------------------------------------------------- tiles


def test_compact_heatmap_keeps_values_and_bounds():
    row = {"cache_key": "k" * 64, "endpoint": "/v1/heatmap", "activity_id": "a",
           "created_at": "2026-12-16T00:00:00Z", "response": HEATMAP_RESULT,
           "request_payload": {"analytic_type": "tcm", "granularity": 100,
                               "date_time": DT, "polygon_aoi": {}}}
    out = compact_heatmap(row)
    assert out["fields"] == ["average_temperature", "min_temperature", "max_temperature"]
    assert out["tiles"] == [[0, 0, 1, 1, 27.4, 27.4, 27.4]]
    assert out["bounds"] == [0, 0, 1, 1] and out["n_tiles"] == 1
    assert out["stats"]["temperature_stats"]["mean"] == 27.4
    assert out["units"] == "°C" and out["source"] == "FortyGuard Temperature API"


def test_compact_analysis_heatmap_uses_value_field():
    response = {"map_data": {"features": [{"properties": {"tile_id": 0, "value": 6.0312},
                "geometry": {"coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}}]},
                "stats_data": {"analytic_type": "exceedance", "units": "hour", "mean": 6.03}}
    out = compact_heatmap({"cache_key": "k", "response": response,
                           "request_payload": {"analytic_type": "exceedance"}})
    assert out["fields"] == ["value"] and out["units"] == "hour"
    assert out["tiles"][0][-1] == 6.03


def test_lru_cache_evicts_oldest():
    cache = LRUCache(max_items=2)
    cache.put("a", 1); cache.put("b", 2); cache.get("a"); cache.put("c", 3)  # noqa: E702
    assert cache.get("b") is None and cache.get("a") == 1 and cache.get("c") == 3


# ------------------------------------------------------------- geocoder

NOMINATIM_ITEMS = [
    {"lat": "33.4484", "lon": "-112.0740", "name": "Phoenix", "display_name": "Phoenix, AZ, USA",
     "boundingbox": ["33.29", "33.92", "-112.32", "-111.92"], "type": "city"},
    {"lat": "51.5", "lon": "-0.12", "name": "Not US", "display_name": "London"},
]


def test_geocoder_parses_filters_caches_and_identifies_itself():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json=NOMINATIM_ITEMS)

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            geo = Geocoder(http, url="https://nominatim.test/search")
            first = await geo.search("Phoenix")
            again = await geo.search("  phoenix ")  # normalised -> cached
            return first, again

    first, again = asyncio.run(go())
    assert len(calls) == 1 and first == again
    assert first == [{"name": "Phoenix", "display_name": "Phoenix, AZ, USA", "latitude": 33.4484,
                      "longitude": -112.074, "bbox": [-112.32, 33.29, -111.92, 33.92], "kind": "city"}]
    params = calls[0].url.params
    assert params["countrycodes"] == "us" and params["format"] == "jsonv2"
    assert calls[0].headers["user-agent"].startswith("HeatVision-AI/")


def test_geocoder_error_is_reported():
    async def go():
        transport = httpx.MockTransport(lambda r: httpx.Response(503))
        async with httpx.AsyncClient(transport=transport) as http:
            await Geocoder(http, url="https://nominatim.test/search").search("x y")

    with pytest.raises(GeocodingError):
        asyncio.run(go())


# ------------------------------------------------------------------ API

AREA = {"latitude": 33.4484, "longitude": -112.074, "size_km": 4, "date_time": DT}


def test_dry_run_is_free_and_reports_cost(api):  # noqa: F811
    client, fg, store = api
    resp = client.post("/api/heatmap/area?dry_run=true", json=AREA)
    body = resp.json()
    assert resp.status_code == 200, body
    assert body["cached"] is False and body["estimated_credits"] == 4220
    assert body["area_km2"] == pytest.approx(16, rel=0.01)
    assert body["daily_budget"]["within_cap"] is True
    assert fg.calls == [] and store.tables["api_jobs"] == []


def test_area_generate_then_tiles_then_dry_run_cached(api):  # noqa: F811
    client, fg, _ = api
    started = client.post("/api/heatmap/area", json=AREA)
    assert started.status_code == 202
    job_id, key = started.json()["job_id"], started.json()["cache_key"]
    for _ in range(200):
        job = client.get(f"/api/jobs/{job_id}?include_result=false").json()
        if job["status"] == "completed":
            break
    assert job["result"] is None and job["summary"]["n_tiles"] == 1
    tiles = client.get(f"/api/heatmap/{key}/tiles").json()
    assert tiles["tiles"] == [[0, 0, 1, 1, 27.4, 27.4, 27.4]]
    dry = client.post("/api/heatmap/area?dry_run=true", json=AREA).json()
    assert dry["cached"] is True and dry["estimated_credits"] == 0
    assert len(fg.submissions) == 1


def test_area_outside_us_is_422(api):  # noqa: F811
    client, fg, _ = api
    resp = client.post("/api/heatmap/area", json={**AREA, "latitude": 51.5, "longitude": -0.12})
    assert resp.status_code == 422 and "United States" in resp.text
    assert fg.calls == []


def test_tiles_bad_or_unknown_key(api):  # noqa: F811
    client, _, _ = api
    assert client.get("/api/heatmap/not-hex/tiles").status_code == 422
    assert client.get(f"/api/heatmap/{'0' * 64}/tiles").status_code == 404


def test_showcase_lists_areas_with_cache_state(api):  # noqa: F811
    client, _, _ = api
    body = client.get("/api/showcase").json()
    assert [a["id"] for a in body] == ["phoenix", "las-vegas", "houston"]
    assert all(a["cached"] is False and len(a["cache_key"]) == 64 for a in body)
    json.dumps(body)


def test_geocode_validation(api):  # noqa: F811
    client, _, _ = api
    assert client.get("/api/geocode?q=a").status_code == 422
