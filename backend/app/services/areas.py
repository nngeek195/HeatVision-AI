"""Grid-snapped square study areas.

A visitor picks a point and a size; the square is centred on the nearest point of
a fixed grid (step = size / 4). Everyone choosing a nearby point therefore asks
for the *identical* area, and the second request is a free cache hit.
"""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.integrations.fortyguard.models import DateTimeSpec, HeatmapRequest

KM_PER_DEG_LAT = 110.574
KM_PER_DEG_LON_EQUATOR = 111.320

SizeKm = Literal[4, 8, 10]  # 16 / 64 / 100 km²


def snapped_square(latitude: float, longitude: float, size_km: float) -> list[list[float]]:
    """Closed lon/lat ring of a size_km × size_km square on the snapping grid."""
    step_km = size_km / 4
    lat_step = step_km / KM_PER_DEG_LAT
    lat_c = round(latitude / lat_step) * lat_step
    km_per_deg_lon = KM_PER_DEG_LON_EQUATOR * math.cos(math.radians(lat_c))
    lon_step = step_km / km_per_deg_lon
    lon_c = round(longitude / lon_step) * lon_step

    half_lat = size_km / 2 / KM_PER_DEG_LAT
    half_lon = size_km / 2 / km_per_deg_lon
    w, e = round(lon_c - half_lon, 6), round(lon_c + half_lon, 6)
    s, n = round(lat_c - half_lat, 6), round(lat_c + half_lat, 6)
    return [[w, s], [e, s], [e, n], [w, n], [w, s]]


class AreaHeatmapRequest(BaseModel):
    """A temperature map for a square around a point (what the map UI sends)."""

    model_config = ConfigDict(extra="forbid")

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    size_km: SizeKm = 8
    date_time: DateTimeSpec
    # Period analysis (Phase 4): over filter_type 2/4 windows FortyGuard can return
    # hours-above-threshold (exceedance), longest run (persistence) or hour of peak.
    analytic_type: Literal["tcm", "time_of_measure", "exceedance", "persistence"] = "tcm"
    threshold: float | None = Field(default=None, ge=-50, le=70, description="°C")
    direction: Literal["above", "below"] | None = None

    def to_heatmap_request(self) -> HeatmapRequest:
        """Raises pydantic.ValidationError if the request is invalid (e.g. leaves the US)."""
        ring = snapped_square(self.latitude, self.longitude, self.size_km)
        return HeatmapRequest(
            aoi={"type": "Polygon", "coordinates": [ring]},
            date_time=self.date_time,
            granularity=100,
            analytic_type=self.analytic_type,
            threshold=self.threshold,
            direction=self.direction,
        )
