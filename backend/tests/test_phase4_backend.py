import random

import pytest

from app.services.analysis import TileGrid, analyse, compare, percentile
from tests.test_api import api  # noqa: F401  (fixture)

DX, DY = 0.00108, 0.0009


def grid_tiles(n=30, value=lambda r, c: 30.0, skew=0.0, drop=()):
    """n x n compact tiles; `skew` shifts each row east by a fraction of a tile (rotated grid)."""
    tiles = []
    for r in range(n):
        for c in range(n):
            if (r, c) in drop:
                continue
            w = -112.0 + c * DX + r * skew * DX
            s = 33.4 + r * DY + c * skew * DY
            v = value(r, c)
            tiles.append([round(w, 5), round(s, 5), round(w + DX, 5), round(s + DY, 5), v, v - 3, v + 3])
    return tiles


def compact(tiles, key="k" * 64, aoi=None):
    return {"cache_key": key, "fields": ["average_temperature", "min_temperature", "max_temperature"],
            "tiles": tiles, "units": "°C", "granularity_m": 100, "aoi": aoi or {"a": 1},
            "date_time": {"start_date": "2025-07-15", "filter_type": 3}}


# ----------------------------------------------------------------- grid


@pytest.mark.parametrize("skew", [0.0, 0.0125, -0.0125])  # 0.0125 tile/row ≈ FortyGuard's drift
def test_grid_indexes_every_tile_even_when_rotated(skew):
    g = TileGrid(grid_tiles(n=80, skew=skew), 0)
    assert len(g.cells) == 6400 and g.collisions == 0
    assert {k[0] for k in g.cells} == set(range(80)) or len({k[0] for k in g.cells}) == 80


def test_grid_handles_missing_tiles():
    g = TileGrid(grid_tiles(n=20, drop={(5, 5), (5, 6), (10, 0)}), 0)
    assert len(g.cells) == 397 and g.collisions == 0


def test_percentile_interpolates():
    assert percentile([0, 10], 50) == 5
    assert percentile([1, 2, 3, 4, 5], 90) == pytest.approx(4.6)


# ------------------------------------------------------------- hotspots


def blocks(r, c):
    if 5 <= r < 10 and 5 <= c < 10:
        return 33.0          # hot block, 25 tiles
    if 20 <= r < 24 and 20 <= c < 24:
        return 27.0          # cool block, 16 tiles
    return 30.0 + random.Random(r * 100 + c).uniform(-0.05, 0.05)


def test_hot_and_cool_spots_found_and_ranked():
    result = analyse(compact(grid_tiles(n=30, value=blocks)), "average_temperature")
    hot, cool = result["hotspots"][0], result["coolspots"][0]
    # The p90/p10 thresholds can pull a few adjacent noise tiles into each block's cluster.
    assert 25 <= hot["n_tiles"] <= 30 and hot["peak"] == 33.0 and hot["difference_from_area_mean"] > 2.0
    assert hot["area_km2"] == pytest.approx(hot["n_tiles"] / 100)
    assert 33.4 + 4 * DY < hot["centroid"]["latitude"] < 33.4 + 11 * DY
    assert 16 <= cool["n_tiles"] <= 22 and cool["peak"] == 27.0 and cool["difference_from_area_mean"] < -2.0
    assert result["provenance"] == "derived" and result["low_contrast"] is False
    assert result["data_boundaries"] == []  # compact blocks are not straight lines across the map


def test_low_contrast_is_flagged():
    flat = lambda r, c: 30.0 + random.Random(r * 7 + c).uniform(-0.04, 0.04)  # noqa: E731
    result = analyse(compact(grid_tiles(n=30, value=flat)), "average_temperature")
    assert result["low_contrast"] is True
    assert all(spot["weak"] for spot in result["hotspots"] + result["coolspots"])


def test_specks_below_min_size_are_ignored():
    def speck(r, c):
        return 35.0 if (r, c) == (3, 3) else 30.0 + random.Random(r * 31 + c).uniform(-0.5, 0.5)
    result = analyse(compact(grid_tiles(n=30, value=speck)), "average_temperature")
    assert all(s["n_tiles"] >= 3 for s in result["hotspots"])


# ------------------------------------------------------------ boundaries


def test_straight_step_band_detected_and_merged():
    # 1 °C drop spread over two adjacent rows (like the Houston band), tiny noise elsewhere
    def stepped(r, c):
        base = 31.0 if r < 14 else (30.5 if r == 14 else 30.0)
        return base + random.Random(r * 1000 + c).uniform(-0.01, 0.01)
    result = analyse(compact(grid_tiles(n=30, value=stepped, skew=0.0125)), "average_temperature")
    [band] = result["data_boundaries"]
    assert band["orientation"] == "east-west" and band["width_tiles"] == 2
    assert band["total_step"] == pytest.approx(-1.0, abs=0.05) and band["min_consistency"] == 1.0
    assert all(s["touches_data_boundary"] for s in result["hotspots"] + result["coolspots"]
               if s["rows"][0] <= 15 and s["rows"][1] >= 13)


def test_smooth_gradient_is_not_a_boundary():
    result = analyse(compact(grid_tiles(n=30, value=lambda r, c: 30 + 0.03 * r)), "average_temperature")
    assert result["data_boundaries"] == []


def test_vertical_boundary_detected():
    result = analyse(compact(grid_tiles(n=30, value=lambda r, c: 30.0 if c < 10 else 31.0)),
                     "average_temperature")
    assert [b["orientation"] for b in result["data_boundaries"]] == ["north-south"]


def test_unknown_field_rejected():
    with pytest.raises(ValueError):
        analyse(compact(grid_tiles(n=10)), "value")


# --------------------------------------------------------------- compare


def test_compare_same_area_gives_per_tile_differences():
    a = compact(grid_tiles(n=10, value=lambda r, c: 30.0), key="a" * 64)
    b = compact(grid_tiles(n=10, value=lambda r, c: 31.5), key="b" * 64)
    out = compare(a, b, "average_temperature")
    assert out["matched_tiles"] == 100 and out["change"]["mean"] == 1.5
    assert out["difference_stats"] == {"min": 1.5, "mean": 1.5, "max": 1.5}
    assert out["difference_tiles"][0][4] == 1.5 and out["provenance"] == "derived"


def test_compare_different_areas_rejected():
    with pytest.raises(ValueError, match="different areas"):
        compare(compact(grid_tiles(n=5)), compact(grid_tiles(n=5), aoi={"b": 2}), "average_temperature")


# ------------------------------------------------------------------- API


def fortyguard_response(tiles):
    return {"map_data": {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"tile_id": i, "average_temperature": t[4],
                                           "min_temperature": t[5], "max_temperature": t[6]},
         "geometry": {"type": "Polygon", "coordinates": [[[t[0], t[1]], [t[2], t[1]], [t[2], t[3]],
                                                          [t[0], t[3]], [t[0], t[1]]]]}}
        for i, t in enumerate(tiles)]},
        "stats_data": {"temperature_stats": {"minimum": 27, "maximum": 33, "mean": 30, "standard_deviation": 1}}}


def store_map(store, key, tiles, date="2025-07-15", aoi=None):
    store.tables["api_results"].append({
        "cache_key": key, "endpoint": "/v1/heatmap", "activity_id": "x", "created_at": "2026-12-16T00:00:00",
        "response": fortyguard_response(tiles),
        "request_payload": {"polygon_aoi": aoi or {"type": "FeatureCollection", "features": [1]},
                            "date_time": {"start_date": date, "filter_type": 3},
                            "granularity": 100, "analytic_type": "tcm"}})


def test_analysis_route(api):  # noqa: F811
    client, fg, store = api
    store_map(store, "a" * 64, grid_tiles(n=30, value=blocks))
    body = client.get(f"/api/heatmap/{'a' * 64}/analysis?field=average_temperature").json()
    assert body["hotspots"][0]["peak"] == 33.0 and body["hotspots"][0]["n_tiles"] >= 25 and fg.calls == []


def test_environment_route_anchors_on_tile_daily_max(api):  # noqa: F811
    client, fg, store = api
    store_map(store, "a" * 64, grid_tiles(n=10, value=lambda r, c: 30.0 + r))
    point = {"latitude": 33.4 + 2.5 * DY, "longitude": -112.0 + 4.5 * DX}  # row 2 -> avg 32, max 35
    dry = client.post(f"/api/heatmap/{'a' * 64}/environment?dry_run=true", json=point).json()
    assert dry["anchor"]["temperature_c"] == 35.0 and dry["anchor"]["source"] == "tile daily maximum"
    assert dry["estimated_credits"] == 2900 and fg.calls == []
    started = client.post(f"/api/heatmap/{'a' * 64}/environment", json=point)
    assert started.status_code == 202 and started.json()["anchor"]["temperature_c"] == 35.0
    sub = [r for r in fg.calls if r.url.path == "/v1/env_params"]
    import json as _json
    payload = _json.loads(sub[0].content)
    assert payload["temperature"] == 35.0 and payload["date_time"] == {"start_date": "2025-07-15", "filter_type": 3}


def test_environment_route_rejects_point_outside_map(api):  # noqa: F811
    client, _, store = api
    store_map(store, "a" * 64, grid_tiles(n=10))
    resp = client.post(f"/api/heatmap/{'a' * 64}/environment?dry_run=true", json={"latitude": 40, "longitude": -100})
    assert resp.status_code == 422 and "outside" in resp.text


def test_related_and_compare_routes(api):  # noqa: F811
    client, _, store = api
    store_map(store, "a" * 64, grid_tiles(n=10, value=lambda r, c: 30.0), date="2025-07-15")
    store_map(store, "b" * 64, grid_tiles(n=10, value=lambda r, c: 29.0), date="2024-07-15")
    store_map(store, "c" * 64, grid_tiles(n=10), aoi={"other": True})
    related = client.get(f"/api/heatmap/{'a' * 64}/related").json()
    assert [r["cache_key"] for r in related] == ["b" * 64]
    out = client.get(f"/api/compare?a={'b' * 64}&b={'a' * 64}").json()
    assert out["change"]["mean"] == 1.0 and out["matched_tiles"] == 100
