"""Compact representation of a stored FortyGuard heatmap for the browser.

FortyGuard returns each tile as a GeoJSON Polygon feature (~0.4 KiB per tile).
Tiles are ~100 m quadrilaterals that are axis-aligned to within about a metre,
so each is sent as its bounding box plus its values (~60 bytes). The values are
FortyGuard's, only rounded for transport (0.01 °C; coordinates to 1e-5° ≈ 1 m).
"""

from __future__ import annotations

from collections import OrderedDict
from typing import Any

TCM_FIELDS = ("average_temperature", "min_temperature", "max_temperature")


def compact_heatmap(row: dict) -> dict[str, Any]:
    """Build the compact payload from an `api_results` row (response + request_payload)."""
    result = row["response"] or {}
    request = row.get("request_payload") or {}
    features = (result.get("map_data") or {}).get("features") or []
    stats = result.get("stats_data") or {}
    analytic_type = request.get("analytic_type", "tcm")

    if analytic_type == "tcm":
        fields = list(TCM_FIELDS)
        units = "°C"
    else:
        fields = ["value"]
        units = stats.get("units")

    tiles: list[list[float | None]] = []
    xs: list[float] = []
    ys: list[float] = []
    for feature in features:
        ring = (feature.get("geometry") or {}).get("coordinates", [[]])[0]
        if not ring:
            continue
        lons = [p[0] for p in ring]
        lats = [p[1] for p in ring]
        box = [round(min(lons), 5), round(min(lats), 5), round(max(lons), 5), round(max(lats), 5)]
        props = feature.get("properties") or {}
        values = [_round(props.get(f)) for f in fields]
        tiles.append(box + values)
        xs += [box[0], box[2]]
        ys += [box[1], box[3]]

    summary = {k: v for k, v in stats.items() if k in ("temperature_stats", "analytic_type",
                                                        "units", "n_cells", "min", "max", "mean")}
    return {
        "cache_key": row["cache_key"],
        "endpoint": row.get("endpoint", "/v1/heatmap"),
        "activity_id": row.get("activity_id"),
        "stored_at": row.get("created_at"),
        "analytic_type": analytic_type,
        "date_time": request.get("date_time"),
        "granularity_m": request.get("granularity"),
        "aoi": request.get("polygon_aoi"),
        "units": units,
        "fields": fields,
        "tile_format": ["west", "south", "east", "north", *fields],
        "tiles": tiles,
        "n_tiles": len(tiles),
        "bounds": [min(xs), min(ys), max(xs), max(ys)] if tiles else None,
        "stats": summary,
        "source": "FortyGuard Temperature API",
    }


def _round(value: Any) -> float | None:
    return round(float(value), 2) if isinstance(value, (int, float)) else None


class LRUCache:
    """Tiny in-process LRU for compacted payloads (avoid refetching multi-MB rows)."""

    def __init__(self, max_items: int = 32) -> None:
        self._data: OrderedDict[str, Any] = OrderedDict()
        self._max = max_items

    def get(self, key: str) -> Any | None:
        if key in self._data:
            self._data.move_to_end(key)
            return self._data[key]
        return None

    def clear(self) -> None:
        self._data.clear()

    def put(self, key: str, value: Any) -> None:
        self._data[key] = value
        self._data.move_to_end(key)
        while len(self._data) > self._max:
            self._data.popitem(last=False)


# Shared in-process cache of compacted heatmaps (API routes, reports, assistant).
COMPACT_CACHE = LRUCache(max_items=32)
