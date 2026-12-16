from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from app.integrations.fortyguard.models import (
    DateTimeSpec,
    EnvironmentRequest,
    HeatmapRequest,
    ring_area_km2,
    utc_today,
)

# ~1 km x 1 km square in downtown Phoenix, AZ
SQUARE = [[-112.08, 33.445], [-112.069236, 33.445], [-112.069236, 33.454], [-112.08, 33.454],
          [-112.08, 33.445]]
DT = {"start_date": "2025-07-15", "filter_type": 3}


def polygon(ring=SQUARE):
    return {"type": "Polygon", "coordinates": [ring]}


def heatmap(**kw):
    return HeatmapRequest(**{"aoi": polygon(), "date_time": DT, **kw})


# ------------------------------------------------------------------ AOI


def test_area_of_one_km_square():
    assert ring_area_km2(SQUARE) == pytest.approx(1.0, rel=0.02)


def test_geometry_feature_and_collection_normalise_to_same_payload_and_key():
    geom = polygon()
    feature = {"type": "Feature", "properties": {"name": "x"}, "geometry": geom}
    collection = {"type": "FeatureCollection", "features": [feature]}
    reqs = [HeatmapRequest(aoi=a, date_time=DT) for a in (geom, feature, collection)]
    assert len({r.cache_key() for r in reqs}) == 1
    assert reqs[0].to_payload()["polygon_aoi"]["features"][0]["properties"] == {}


def test_payload_matches_official_client_shape():
    payload = heatmap(date_time={"start_date": "2024-07-15", "start_time": "14:00",
                                 "filter_type": 1}).to_payload()
    assert set(payload) == {"polygon_aoi", "date_time", "granularity", "analytic_type"}
    assert payload["date_time"] == {"start_date": "2024-07-15", "start_time": "14:00", "filter_type": 1}
    assert payload["granularity"] == 100 and payload["analytic_type"] == "tcm"


@pytest.mark.parametrize("ring, message", [
    (SQUARE[:-1], "closed"),
    ([[-0.13, 51.5], [-0.12, 51.5], [-0.12, 51.51], [-0.13, 51.5]], "United States"),   # London
    ([[-112.3, 33.3], [-111.9, 33.3], [-111.9, 33.6], [-112.3, 33.6], [-112.3, 33.3]], "km²"),
    ([[-112.08, 33.445], [-112.08, 33.445], [-112.08, 33.445], [-112.08, 33.445]], "zero area"),
    ([[200, 33.4], [-112.0, 33.4], [-112.0, 33.5], [200, 33.4]], "valid ranges"),
])
def test_invalid_aoi_rejected(ring, message):
    with pytest.raises(ValidationError, match=message):
        heatmap(aoi=polygon(ring))


def test_polygon_with_hole_rejected():
    with pytest.raises(ValidationError, match="exactly one ring"):
        heatmap(aoi={"type": "Polygon", "coordinates": [SQUARE, SQUARE]})


def test_multiple_features_rejected():
    feature = {"type": "Feature", "geometry": polygon()}
    with pytest.raises(ValidationError, match="exactly one"):
        heatmap(aoi={"type": "FeatureCollection", "features": [feature, feature]})


# ------------------------------------------------------------- analysis


def test_exceedance_requires_threshold_and_direction():
    with pytest.raises(ValidationError, match="threshold"):
        heatmap(analytic_type="exceedance")
    ok = heatmap(analytic_type="exceedance", threshold=35, direction="above")
    assert ok.to_payload()["threshold"] == 35 and ok.to_payload()["direction"] == "above"


def test_tcm_ignores_threshold_so_cache_key_is_stable():
    assert heatmap(threshold=30, direction="above").cache_key() == heatmap().cache_key()


def test_granularity_must_be_documented_value():
    with pytest.raises(ValidationError):
        heatmap(granularity=50)


# ---------------------------------------------------------------- dates


@pytest.mark.parametrize("spec, message", [
    ({"start_date": "2020-12-31", "filter_type": 3}, "2021-01-01"),
    ({"start_date": (utc_today() + timedelta(days=1)).isoformat(), "filter_type": 3}, "future"),
    ({"start_date": "2025-07-15", "filter_type": 1}, "start_time"),
    ({"start_date": "2025-07-15", "filter_type": 1, "start_time": "25:00"}, "HH:MM"),
    ({"start_date": "2025-07-15", "filter_type": 2, "start_time": "15:00", "end_time": "09:00"}, "after"),
    ({"start_date": "2025-07-15", "filter_type": 3, "start_time": "09:00"}, "only start_date"),
    ({"start_date": "2025-07-01", "filter_type": 4, "end_date": "2025-08-15"}, "31 days"),
    ({"start_date": "2025-07-01", "filter_type": 4}, "end_date"),
    ({"start_date": "2025-07-01", "filter_type": 5}, "filter_type"),
])
def test_invalid_date_time_rejected(spec, message):
    with pytest.raises(ValidationError, match=message):
        DateTimeSpec(**spec)


def test_valid_filter_types():
    assert DateTimeSpec(start_date=date(2025, 7, 15), filter_type=2, start_time="09:00",
                        end_time="17:00").to_payload()["end_time"] == "17:00"
    assert DateTimeSpec(start_date=date(2025, 7, 1), filter_type=4,
                        end_date=date(2025, 7, 31)).to_payload()["end_date"] == "2025-07-31"


# ---------------------------------------------------------- environment


def env(**kw):
    return EnvironmentRequest(**{"latitude": 33.4484, "longitude": -112.074, "temperature": 35,
                                 "date_time": DT, **kw})


def test_environment_payload_and_analysis_normalised():
    req = env(analysis=["relative_humidity_percent", "heat_index_celsius", "heat_index_celsius"])
    assert req.to_payload()["analysis"] == ["heat_index_celsius", "relative_humidity_percent"]
    assert env().cache_key() != req.cache_key()


@pytest.mark.parametrize("kw, message", [
    ({"latitude": 51.5, "longitude": -0.12}, "United States"),
    ({"analysis": ["made_up"]}, "unknown"),
    ({"analysis": []}, "empty"),
    ({"temperature": 99}, "less than or equal"),
])
def test_invalid_environment_rejected(kw, message):
    with pytest.raises(ValidationError, match=message):
        env(**kw)


def test_unknown_fields_rejected():
    with pytest.raises(ValidationError):
        env(api_key="x")


# ~9.9 km x 9.9 km square (~98 km²) in Phoenix
BIG = [[-112.127, 33.40], [-112.02, 33.40], [-112.02, 33.4895], [-112.127, 33.4895], [-112.127, 33.40]]


def test_hundred_km2_area_allowed_at_100m():
    req = heatmap(aoi=polygon(BIG))
    assert 95 < req.area_km2 < 100


def test_too_many_tiles_at_fine_granularity_rejected():
    with pytest.raises(ValidationError, match="tiles"):
        heatmap(aoi=polygon(BIG), granularity=60)
