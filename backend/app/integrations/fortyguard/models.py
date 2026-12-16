"""Validated request models for the FortyGuard endpoints we use.

Every rule here mirrors the official quickstart client (`fortyguard/client.py`)
and the "Known Limitations" page of docs-api.fortyguard.com. Validation runs
*before* any paid call, so malformed requests never reach FortyGuard.

Each model produces the exact JSON payload FortyGuard expects (`to_payload`) and
a stable cache key (`cache_key`) so identical requests are only paid for once.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import date, datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.config import get_settings

EARLIEST_DATE = date(2021, 1, 1)   # quickstart README: catalogue covers 2021 → today
MAX_RANGE_DAYS = 31                # filter_type 4: end date at most 31 days after start
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

# Approximate bounding boxes (lon_min, lat_min, lon_max, lat_max). FortyGuard's
# coverage is US-only; these boxes reject obvious mistakes for free. They also
# include slivers of Canada/Mexico — FortyGuard remains the authority.
US_BOXES: dict[str, tuple[float, float, float, float]] = {
    "contiguous US": (-125.0, 24.4, -66.9, 49.4),
    "Alaska": (-179.2, 51.2, -129.9, 71.4),
    "Hawaii": (-160.3, 18.9, -154.8, 22.3),
}

ENV_PARAMS_ANALYSES: tuple[str, ...] = (
    "heat_index_celsius", "apparent_temperature_celsius", "wet_bulb_temperature_celsius",
    "relative_humidity_percent", "precipitation_mm", "cloud_cover_octas",
    "air_quality:idx", "air_quality_no2:idx", "air_quality_o3:idx",
    "air_quality_pm2p5:idx", "air_quality_pm10:idx", "air_quality_so2:idx",
    "aqi_us_co", "methane_ppb", "co2_ppm", "elevation", "solar_irradiance",
)


def utc_today() -> date:
    return datetime.now(timezone.utc).date()


def in_us_box(lon: float, lat: float) -> str | None:
    for name, (x0, y0, x1, y1) in US_BOXES.items():
        if x0 <= lon <= x1 and y0 <= lat <= y1:
            return name
    return None


def ring_area_km2(ring: list[list[float]]) -> float:
    """Approximate area of a lon/lat ring (equirectangular projection, shoelace).

    Accurate to well under 1% for city-scale areas, which is all we need to
    enforce an area cap.
    """
    lat0 = math.radians(sum(p[1] for p in ring) / len(ring))
    kx = 111.320 * math.cos(lat0)  # km per degree of longitude
    ky = 110.574                   # km per degree of latitude
    pts = [(p[0] * kx, p[1] * ky) for p in ring]
    twice_area = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:], strict=False))
    return abs(twice_area) / 2


def make_cache_key(endpoint: str, payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(f"{endpoint}\n{canonical}".encode()).hexdigest()


class DateTimeSpec(BaseModel):
    """FortyGuard `date_time` object.

    filter_type: 1 = single hour (start_time), 2 = range of hours on one day
    (start_time + end_time), 3 = single day, 4 = range of days (end_date, ≤31 days).
    """

    model_config = ConfigDict(extra="forbid")

    start_date: date
    filter_type: Literal[1, 2, 3, 4]
    start_time: str | None = None
    end_time: str | None = None
    end_date: date | None = None

    @field_validator("start_time", "end_time")
    @classmethod
    def _valid_time(cls, value: str | None) -> str | None:
        if value is not None and not _TIME_RE.match(value):
            raise ValueError("time must be HH:MM in 24-hour format")
        return value

    @model_validator(mode="after")
    def _check_combination(self) -> DateTimeSpec:
        today = utc_today()
        if self.start_date < EARLIEST_DATE:
            raise ValueError(f"start_date must be on or after {EARLIEST_DATE.isoformat()}")
        if self.start_date > today:
            raise ValueError("start_date cannot be in the future (forecasts are not supported)")

        ft = self.filter_type
        if ft == 1:
            if not self.start_time:
                raise ValueError("filter_type 1 (single hour) requires start_time")
            if self.end_time or self.end_date:
                raise ValueError("filter_type 1 takes only start_date and start_time")
        elif ft == 2:
            if not (self.start_time and self.end_time):
                raise ValueError("filter_type 2 (range of hours) requires start_time and end_time")
            if self.end_time <= self.start_time:
                raise ValueError("end_time must be after start_time (same day)")
            if self.end_date:
                raise ValueError("filter_type 2 is a same-day range; do not pass end_date")
        elif ft == 3:
            if self.start_time or self.end_time or self.end_date:
                raise ValueError("filter_type 3 (single day) takes only start_date")
        elif ft == 4:
            if not self.end_date:
                raise ValueError("filter_type 4 (range of days) requires end_date")
            if self.start_time or self.end_time:
                raise ValueError("filter_type 4 does not take times")
            if self.end_date <= self.start_date:
                raise ValueError("end_date must be after start_date")
            if (self.end_date - self.start_date).days > MAX_RANGE_DAYS:
                raise ValueError(f"date range cannot exceed {MAX_RANGE_DAYS} days")
            if self.end_date > today:
                raise ValueError("end_date cannot be in the future")
        return self

    def to_payload(self) -> dict[str, Any]:
        # Same shape the official client builds: only the fields that are set.
        payload: dict[str, Any] = {
            "start_date": self.start_date.isoformat(),
            "filter_type": self.filter_type,
        }
        if self.start_time is not None:
            payload["start_time"] = self.start_time
        if self.end_time is not None:
            payload["end_time"] = self.end_time
        if self.end_date is not None:
            payload["end_date"] = self.end_date.isoformat()
        return payload


class HeatmapRequest(BaseModel):
    """Request for `POST /v1/heatmap`.

    `aoi` accepts a GeoJSON Polygon geometry, a Feature, or a FeatureCollection
    with exactly one Polygon feature. Properties are discarded; FortyGuard only
    needs the geometry.
    """

    model_config = ConfigDict(extra="forbid")

    aoi: dict[str, Any]
    date_time: DateTimeSpec
    granularity: Literal[60, 80, 100] = 100
    analytic_type: Literal["tcm", "time_of_measure", "exceedance", "persistence"] = "tcm"
    threshold: float | None = Field(default=None, ge=-50, le=70, description="°C")
    direction: Literal["above", "below"] | None = None

    @field_validator("aoi")
    @classmethod
    def _normalise_aoi(cls, aoi: dict[str, Any]) -> dict[str, Any]:
        ring = _extract_ring(aoi)
        settings = get_settings()
        if len(ring) < 4:
            raise ValueError("polygon ring needs at least 4 positions (first = last)")
        if len(ring) > settings.max_aoi_vertices:
            raise ValueError(f"polygon has more than {settings.max_aoi_vertices} vertices")
        for pos in ring:
            if not (isinstance(pos, (list, tuple)) and len(pos) >= 2
                    and all(isinstance(v, (int, float)) and math.isfinite(v) for v in pos[:2])):
                raise ValueError("each position must be [longitude, latitude] numbers")
            if not (-180 <= pos[0] <= 180 and -90 <= pos[1] <= 90):
                raise ValueError("coordinates must be [longitude, latitude] within valid ranges")
        ring = [[round(float(p[0]), 6), round(float(p[1]), 6)] for p in ring]
        if ring[0] != ring[-1]:
            raise ValueError("polygon ring must be closed (first and last positions identical)")

        regions = {in_us_box(lon, lat) for lon, lat in ring}
        if None in regions or len(regions) != 1:
            raise ValueError("area must lie within the United States (FortyGuard coverage is US-only)")

        area = ring_area_km2(ring)
        if area <= 0:
            raise ValueError("polygon has zero area")
        if area > settings.max_aoi_km2:
            raise ValueError(
                f"area is {area:.2f} km²; this demo allows at most {settings.max_aoi_km2:g} km²"
            )
        return {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "properties": {},
                "geometry": {"type": "Polygon", "coordinates": [ring]},
            }],
        }

    @model_validator(mode="after")
    def _check_tile_count(self) -> HeatmapRequest:
        limit = get_settings().max_estimated_tiles
        tiles = self.area_km2 * 1_000_000 / self.granularity**2
        if tiles > limit:
            raise ValueError(
                f"about {tiles:,.0f} tiles at {self.granularity} m would be too large to display; "
                f"use a coarser granularity or a smaller area (limit {limit:,} tiles)"
            )
        return self

    @model_validator(mode="after")
    def _check_analysis(self) -> HeatmapRequest:
        if self.analytic_type in ("exceedance", "persistence"):
            if self.threshold is None or self.direction is None:
                raise ValueError(
                    f"analytic_type '{self.analytic_type}' requires threshold (°C) and direction"
                )
        else:
            # Ignored by the API for tcm/time_of_measure; drop them so they
            # don't create distinct cache entries for identical results.
            self.threshold = None
            self.direction = None
        return self

    @property
    def area_km2(self) -> float:
        return ring_area_km2(self.aoi["features"][0]["geometry"]["coordinates"][0])

    def to_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "polygon_aoi": self.aoi,
            "date_time": self.date_time.to_payload(),
            "granularity": self.granularity,
            "analytic_type": self.analytic_type,
        }
        if self.threshold is not None:
            payload["threshold"] = self.threshold
        if self.direction is not None:
            payload["direction"] = self.direction
        return payload

    def cache_key(self) -> str:
        return make_cache_key("/v1/heatmap", self.to_payload())


class EnvironmentRequest(BaseModel):
    """Request for `POST /v1/env_params`.

    FortyGuard requires a reference air `temperature` (°C) and applies it to
    every hour of the window; derived values such as heat index depend on it.
    """

    model_config = ConfigDict(extra="forbid")

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    temperature: float = Field(ge=-60, le=60, description="reference air temperature, °C")
    date_time: DateTimeSpec
    analysis: list[str] | None = None

    @model_validator(mode="after")
    def _check(self) -> EnvironmentRequest:
        if in_us_box(self.longitude, self.latitude) is None:
            raise ValueError("point must lie within the United States (FortyGuard coverage is US-only)")
        self.latitude = round(self.latitude, 6)
        self.longitude = round(self.longitude, 6)
        self.temperature = round(self.temperature, 4)
        if self.analysis is not None:
            unknown = sorted(set(self.analysis) - set(ENV_PARAMS_ANALYSES))
            if unknown:
                raise ValueError(f"unknown analysis names: {unknown}")
            if not self.analysis:
                raise ValueError("analysis, if given, must not be empty")
            self.analysis = sorted(set(self.analysis))
        return self

    def to_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "latitude": self.latitude,
            "longitude": self.longitude,
            "temperature": self.temperature,
            "date_time": self.date_time.to_payload(),
        }
        if self.analysis is not None:
            payload["analysis"] = self.analysis
        return payload

    def cache_key(self) -> str:
        return make_cache_key("/v1/env_params", self.to_payload())


def _extract_ring(aoi: dict[str, Any]) -> list:
    """Return the exterior ring of a single Polygon from Geometry/Feature/FeatureCollection."""
    kind = aoi.get("type")
    if kind == "FeatureCollection":
        features = aoi.get("features") or []
        if len(features) != 1:
            raise ValueError("FeatureCollection must contain exactly one Polygon feature")
        return _extract_ring(features[0])
    if kind == "Feature":
        return _extract_ring(aoi.get("geometry") or {})
    if kind == "Polygon":
        rings = aoi.get("coordinates")
        if not isinstance(rings, list) or len(rings) != 1 or not isinstance(rings[0], list):
            raise ValueError("Polygon must have exactly one ring (holes are not supported)")
        return rings[0]
    raise ValueError("aoi must be a GeoJSON Polygon, Feature, or FeatureCollection")
