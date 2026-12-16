"""Environmental conditions at a map tile: reference-temperature anchoring (shared by API, reports, assistant).

FortyGuard env_params needs a reference air temperature and applies it to every
hour. HeatVision takes it from the measured map: the tile containing the point,
its daily maximum (full-day maps) or its value at that hour (single-hour maps) —
the method used by FortyGuard's official quickstart.
"""

from __future__ import annotations

from app.integrations.fortyguard.models import EnvironmentRequest


def anchor_for(compact: dict, latitude: float, longitude: float) -> dict:
    """Raises ValueError with a user-facing message if the point/map is unsuitable."""
    dt = compact.get("date_time") or {}
    if compact["analytic_type"] != "tcm" or dt.get("filter_type") not in (1, 3):
        raise ValueError("Environmental conditions need a single-day or single-hour temperature map.")
    tile = next((t for t in compact["tiles"] if t[0] <= longitude <= t[2] and t[1] <= latitude <= t[3]), None)
    if tile is None:
        raise ValueError("That point is outside this map.")
    if dt["filter_type"] == 3:
        value, source = tile[4 + compact["fields"].index("max_temperature")], "tile daily maximum"
    else:
        value, source = tile[4 + compact["fields"].index("average_temperature")], f"tile temperature at {dt.get('start_time')}"
    if value is None:
        raise ValueError("That tile has no temperature value.")
    return {
        "tile": tile[:4],
        "tile_centre": {"latitude": round((tile[1] + tile[3]) / 2, 6), "longitude": round((tile[0] + tile[2]) / 2, 6)},
        "temperature_c": round(value, 2),
        "source": source,
        "date": dt["start_date"],
        "map_cache_key": compact["cache_key"],
    }


def env_request_for(anchor: dict) -> EnvironmentRequest:
    """The (cacheable) env_params request for an anchor: tile centre, 24 h series for the map's date."""
    return EnvironmentRequest(
        latitude=anchor["tile_centre"]["latitude"], longitude=anchor["tile_centre"]["longitude"],
        temperature=anchor["temperature_c"],
        date_time={"start_date": anchor["date"], "filter_type": 3},
    )


def summarise_env(result: dict) -> dict:
    """Compact, model-friendly digest of an env_params result (used by reports and the assistant)."""
    loc = result["locations"][0]
    p = loc["parameters"]
    hours = [t[11:16] for t in result["metadata"]["timestamps"]]

    def rng(key):
        vals = [v for v in p.get(key) or [] if v is not None]
        return {"min": min(vals), "max": max(vals), "mean": round(sum(vals) / len(vals), 1)} if vals else None

    apparent = p.get("apparent_temperature_celsius") or []
    peak_i = max((i for i, v in enumerate(apparent) if v is not None), key=lambda i: apparent[i], default=None)
    precip = [v for v in p.get("precipitation_mm") or [] if v is not None]
    return {
        "timezone": result["metadata"].get("timezone"),
        "peak_feels_like_c": apparent[peak_i] if peak_i is not None else None,
        "peak_feels_like_hour_local": hours[peak_i] if peak_i is not None else None,
        "heat_index_at_peak_hour_c": (p.get("heat_index_celsius") or [None] * 24)[peak_i] if peak_i is not None else None,
        "feels_like_c": rng("apparent_temperature_celsius"),
        "wet_bulb_c": rng("wet_bulb_temperature_celsius"),
        "relative_humidity_pct": rng("relative_humidity_percent"),
        "precipitation_total_mm": round(sum(precip), 1) if precip else None,
        "cloud_cover": rng("cloud_cover_octas"),
        "air_quality_index": rng("air_quality:idx"),
        "pm2p5_index": rng("air_quality_pm2p5:idx"),
        "ozone_index": rng("air_quality_o3:idx"),
        "clear_sky_solar_w_m2": (loc.get("solar_irradiance") or {}).get("clear_sky"),
        "unavailable": sorted(k for k, v in p.items() if isinstance(v, list) and all(x is None for x in v)),
        "caveat": "Heat index uses one reference temperature for all hours; meaningful only near the peak hour.",
    }
