"""Report templates, data-readiness checks and PDF generation.

Templates (all built only from data already stored in HeatVision):
  overview       Area Heat Overview: map, measured stats, distribution, hot/cool spots, data
                 quality, saved conditions, methodology.
  over_time      Heat Over Time: one area, a target date and up to 3 days before and after
                 (each day a separate FortyGuard map), plus the same date in other years if saved.
                 Future days are skipped: FortyGuard rejects future dates (verified 2026-12-16).
  hotspot_brief  Hotspot & Conditions Brief: ranked spots, conditions at hot spot H1 vs the
                 selected place, saved period layers.

`prepare()` lists what is missing (and its credit cost) — nothing is ever fetched here.
The caller fetches missing items through the normal, confirmed, budget-guarded job flow,
then calls `generate()`.
"""

from __future__ import annotations

import asyncio
import functools
import json
import re
import statistics
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.config import PROJECT_ROOT
from app.integrations.fortyguard.models import utc_today
from app.reports import charts
from app.reports.pdf import Spacer, build_pdf, image, keep, note, p, provenance, table
from app.services import analysis
from app.services.areas import AreaHeatmapRequest
from app.services.environment import anchor_for, env_request_for, summarise_env
from app.services.jobs import JobService
from app.services.tiles import COMPACT_CACHE, compact_heatmap

REPORT_DIR = PROJECT_ROOT / "backend" / "outputs" / "reports"
_KEY_RE = re.compile(r"^[0-9a-f]{64}$")

# Chart drawing and PDF layout are CPU work (1–3 s per report). They run on one dedicated
# thread so the server keeps answering other requests, and matplotlib never draws two
# figures at once (pyplot is not thread-safe).
_RENDER_POOL = ThreadPoolExecutor(max_workers=1, thread_name_prefix="report-render")


async def _render(fn, *args, **kwargs):
    return await asyncio.get_running_loop().run_in_executor(_RENDER_POOL, functools.partial(fn, *args, **kwargs))

Template = Literal["overview", "over_time", "hotspot_brief"]

TEMPLATES = [
    {"id": "overview", "title": "Area Heat Overview",
     "description": "Map, measured statistics, temperature distribution, hot and cool spots, data quality and saved conditions for one map."},
    {"id": "over_time", "title": "Heat Over Time",
     "description": "One area across a target date and up to 3 days before and after (historical dates only), plus the same date in other saved years."},
    {"id": "hotspot_brief", "title": "Hotspot & Conditions Brief",
     "description": "Ranked hot and cool spots, conditions at the hottest spot compared with the selected place, and saved period analyses."},
]


class ReportParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    template: Template
    label: str = Field(default="Selected area", max_length=120)
    unit: Literal["F", "C"] = "F"
    cache_key: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")      # overview / hotspot_brief
    metric: Literal["average_temperature", "max_temperature", "min_temperature"] = "average_temperature"
    latitude: float | None = Field(default=None, ge=-90, le=90)                # selected place
    longitude: float | None = Field(default=None, ge=-180, le=180)
    size_km: Literal[4, 8, 10] = 8                                             # over_time
    target_date: date | None = None
    days_before: int = Field(default=3, ge=0, le=3)
    days_after: int = Field(default=3, ge=0, le=3)


class ReportNotReady(Exception):
    def __init__(self, missing: list[dict]) -> None:
        super().__init__("Required data is missing")
        self.missing = missing


METRIC_LABEL = {"average_temperature": "Daily average", "max_temperature": "Daily maximum",
                "min_temperature": "Daily minimum"}


class ReportService:
    def __init__(self, jobs: JobService, guard, *, retention_days: float = 7.0, max_total_mb: float = 500.0) -> None:
        self._jobs = jobs
        self._guard = guard
        self._retention_s = retention_days * 86_400
        self._max_total_bytes = max_total_mb * 1024 * 1024
        REPORT_DIR.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------ data access

    def cleanup(self, now: float | None = None) -> int:
        """Delete reports older than the retention age, then the oldest while over the size cap."""
        now = time.time() if now is None else now
        pdfs = sorted(REPORT_DIR.glob("*.pdf"), key=lambda f: f.stat().st_mtime)
        removed, kept = 0, []
        for pdf in pdfs:
            if now - pdf.stat().st_mtime > self._retention_s:
                self._delete(pdf)
                removed += 1
            else:
                kept.append(pdf)
        total = sum(f.stat().st_size for f in kept)
        while kept and total > self._max_total_bytes:
            oldest = kept.pop(0)
            total -= oldest.stat().st_size
            self._delete(oldest)
            removed += 1
        return removed

    @staticmethod
    def _delete(pdf: Path) -> None:
        pdf.unlink(missing_ok=True)
        pdf.with_suffix(".json").unlink(missing_ok=True)

    async def compact(self, cache_key: str) -> dict | None:
        if not isinstance(cache_key, str) or not _KEY_RE.match(cache_key):
            return None  # e.g. a malformed key from the assistant: treat as "not saved"
        cached = COMPACT_CACHE.get(cache_key)
        if cached is not None:
            return cached
        row = await self._jobs.result_row(cache_key)
        if row is None or row["endpoint"] != "/v1/heatmap":
            return None
        compact = compact_heatmap(row)
        COMPACT_CACHE.put(cache_key, compact)
        return compact

    async def env_for(self, compact: dict, lat: float, lon: float) -> tuple[dict | None, dict | None, str | None]:
        """(anchor, saved env result or None, env cache key) for a point on a map."""
        try:
            anchor = anchor_for(compact, lat, lon)
        except ValueError:
            return None, None, None
        req = env_request_for(anchor)
        key = req.cache_key()
        row = await self._jobs.result_row(key)
        return anchor, (row or {}).get("response"), key

    # --------------------------------------------------------------- prepare

    async def prepare(self, prm: ReportParams) -> dict[str, Any]:
        """What the template needs, what is saved, and what is missing (with credit cost)."""
        required: list[dict] = []
        optional: list[dict] = []
        notes: list[str] = []
        env_cost = self._guard.cost_of("/v1/env_params")
        map_cost = self._guard.cost_of("/v1/heatmap")

        if prm.template in ("overview", "hotspot_brief"):
            if not prm.cache_key:
                return {"ready": False, "error": "Choose a saved map first.", "missing_required": [],
                        "missing_optional": [], "notes": [], "estimated_credits": 0}
            compact = await self.compact(prm.cache_key)
            if compact is None:
                return {"ready": False, "error": "That map is not saved.", "missing_required": [],
                        "missing_optional": [], "notes": [], "estimated_credits": 0}
            points = []
            if prm.latitude is not None and prm.longitude is not None:
                points.append(("the selected place", prm.latitude, prm.longitude))
            if prm.template == "hotspot_brief":
                try:
                    a = analysis.analyse(compact, prm.metric)
                    if a["hotspots"]:
                        h1 = a["hotspots"][0]["centroid"]
                        points.append(("hot spot H1", h1["latitude"], h1["longitude"]))
                except ValueError:
                    pass
            for name, lat, lon in points:
                anchor, env, _ = await self.env_for(compact, lat, lon)
                if anchor and env is None:
                    optional.append({"kind": "conditions", "label": f"Environmental conditions at {name}",
                                     "endpoint": f"/api/heatmap/{prm.cache_key}/environment",
                                     "body": {"latitude": lat, "longitude": lon}, "credits": env_cost})

        else:  # over_time
            if prm.latitude is None or prm.longitude is None or prm.target_date is None:
                return {"ready": False, "error": "Choose a place and a target date.", "missing_required": [],
                        "missing_optional": [], "notes": [], "estimated_credits": 0}
            today = utc_today()
            for d in self._dates(prm):
                if d > today:
                    notes.append(f"{d.isoformat()} is in the future and was skipped: FortyGuard does not provide "
                                 "forecasts (future dates are rejected).")
                    continue
                if d < date(2021, 1, 1):
                    notes.append(f"{d.isoformat()} is before FortyGuard's catalogue (2021-01-01) and was skipped.")
                    continue
                body = {"latitude": prm.latitude, "longitude": prm.longitude, "size_km": prm.size_km,
                        "date_time": {"start_date": d.isoformat(), "filter_type": 3}}
                key = AreaHeatmapRequest(**body).to_heatmap_request().cache_key()
                if await self.compact(key) is None:
                    required.append({"kind": "map", "label": f"Temperature map for {d.isoformat()}",
                                     "endpoint": "/api/heatmap/area", "body": body, "credits": map_cost,
                                     "date": d.isoformat()})
        total = sum(i["credits"] for i in required)
        return {"ready": not required, "missing_required": required, "missing_optional": optional,
                "notes": notes, "estimated_credits": total,
                "estimated_credits_with_optional": total + sum(i["credits"] for i in optional)}

    @staticmethod
    def _dates(prm: ReportParams) -> list[date]:
        t = prm.target_date
        return [t + timedelta(days=k) for k in range(-prm.days_before, prm.days_after + 1)]

    # -------------------------------------------------------------- generate

    async def generate(self, prm: ReportParams) -> dict[str, Any]:
        plan = await self.prepare(prm)
        if plan.get("error"):
            raise ValueError(plan["error"])
        if plan["missing_required"]:
            raise ReportNotReady(plan["missing_required"])
        builder = {"overview": self._overview, "over_time": self._over_time,
                   "hotspot_brief": self._hotspot_brief}[prm.template]
        title, story = await builder(prm, plan)
        pdf, pages = await _render(build_pdf, story, title=title, subtitle_footer="Measured / derived / model-derived labels "
                               "mark the source of every value.")
        report_id = uuid.uuid4().hex
        (REPORT_DIR / f"{report_id}.pdf").write_bytes(pdf)
        meta = {"report_id": report_id, "template": prm.template, "title": title, "pages": pages,
                "size_kb": round(len(pdf) / 1024, 1), "created_at": datetime.now(timezone.utc).isoformat(),
                "params": json.loads(prm.model_dump_json())}
        (REPORT_DIR / f"{report_id}.json").write_text(json.dumps(meta, indent=2))
        return {**meta, "url": f"/api/reports/{report_id}.pdf"}

    @staticmethod
    def path_for(report_id: str) -> Path | None:
        path = REPORT_DIR / f"{report_id}.pdf"
        return path if path.is_file() else None

    # ------------------------------------------------------------ formatting

    @staticmethod
    def _fmt(unit: str):
        def t(c):
            if c is None:
                return "—"
            return f"{charts.to_unit(c, unit):.1f} °{unit} ({c:.1f} °C)" if unit == "F" else f"{c:.2f} °C"

        def d(c):  # difference, no +32
            if c is None:
                return "—"
            v = c * 9 / 5 if unit == "F" else c
            return f"{'+' if v > 0 else ''}{v:.2f} °{unit}"

        def bare(c):
            return f"{charts.to_unit(c, unit):.1f}"
        return t, d, bare

    def _period_text(self, dt: dict) -> str:
        if dt.get("filter_type") == 1:
            return f"{dt['start_date']}, {dt['start_time']} local time"
        if dt.get("filter_type") == 4:
            return f"{dt['start_date']} to {dt['end_date']}"
        return f"{dt['start_date']}, full day"

    def _methodology(self, extra: list[str] | None = None) -> list:
        items = [
            "<b>Measured:</b> FortyGuard tile temperatures (°C) from the FortyGuard Temperature API, ~100 m tiles. "
            "Values are FortyGuard's, rounded to 0.01 °C. Display in °F is a conversion only.",
            "<b>Derived:</b> HeatVision calculations from measured tiles — statistics, hot/cool spots (tiles at or above "
            "the 90th / at or below the 10th percentile, 4-connected clusters of at least 3 tiles, ranked by size × "
            "difference from the area mean; spots within 0.3 °C of the mean are marked weak), data-boundary detection "
            "(straight bands where ≥70% of neighbouring tile pairs jump the same way by ≥6× the typical difference) "
            "and date-to-date differences.",
            "<b>Model-derived:</b> FortyGuard env_params (hourly feels-like, wet-bulb, humidity, air-quality indices, "
            "clear-sky solar). FortyGuard applies one reference temperature to all hours (here: the tile's measured "
            "daily maximum), so heat index is meaningful only near the peak hour. Resolved on a coarse (~km) grid.",
            "<b>Not included:</b> forecasts (FortyGuard rejects future dates) and any advice or recommendations.",
            "Coverage is limited to supported U.S. regions. Report maps show FortyGuard tiles without a street basemap.",
        ] + (extra or [])
        return [p("Methodology and data sources", "h2")] + [p(f"• {i}") for i in items]

    # ---------------------------------------------------------------- templates

    def _stats_rows(self, compact: dict, t, d) -> list[list]:
        rows = [["Metric", "Coolest tile", "Average", "Warmest tile", "Spread", "Std. dev."]]
        fields = compact["fields"] if compact["date_time"].get("filter_type") != 1 else ["average_temperature"]
        for f in fields:
            vals = [x[4 + compact["fields"].index(f)] for x in compact["tiles"]]
            vals = [v for v in vals if v is not None]
            label = METRIC_LABEL.get(f, f) if compact["date_time"].get("filter_type") != 1 else "Temperature at that hour"
            rows.append([label, t(min(vals)), t(statistics.fmean(vals)), t(max(vals)),
                         d(max(vals) - min(vals)).lstrip("+"), d(statistics.pstdev(vals)).lstrip("+")])
        return rows

    def _spot_rows(self, spots: list[dict], kind: str, t, d) -> list[list]:
        rows = [["Spot", "Mean", "vs area mean", "Area", "Location (lat, lon)", "Flags"]]
        for s in spots:
            flags = ", ".join(x for x, on in (("weak", s["weak"]), ("touches data boundary", s["touches_data_boundary"])) if on)
            rows.append([f"{'H' if kind == 'hot' else 'C'}{s['rank']}", t(s["mean"]), d(s["difference_from_area_mean"]),
                         f"{s['area_km2']:.2f} km²", f"{s['centroid']['latitude']:.4f}, {s['centroid']['longitude']:.4f}",
                         flags or "—"])
        return rows

    def _quality_notes(self, a: dict, d) -> list:
        out = []
        if a["low_contrast"]:
            out.append(note(f"<b>Low contrast:</b> every spot is within {d(0.3).lstrip('+')} of the area average, so the "
                            "spots are statistical ranks rather than meaningful hot or cool areas."))
        for b in a["data_boundaries"]:
            out.append(note(f"<b>Possible data boundary:</b> a straight {b['orientation']} band ({b['width_tiles']} tiles, "
                            f"dashed line on the map) across which values {'drop' if b['total_step'] < 0 else 'rise'} by "
                            f"{d(abs(b['total_step'])).lstrip('+')} going {'north' if b['orientation'] == 'east-west' else 'east'}; "
                            f"{round(b['min_consistency'] * 100)}% of neighbouring tile pairs jump the same way (typical "
                            f"difference {d(b['typical_neighbour_difference']).lstrip('+')}). Likely an artefact of the "
                            "underlying model grid — treat differences across it with caution."))
        return out

    async def _env_section(self, title: str, env: dict, anchor: dict, prm: ReportParams, t) -> list:
        s = summarise_env(env)
        hours = [x[11:16] for x in env["metadata"]["timestamps"]]
        prm_p = env["locations"][0]["parameters"]
        conv = (lambda c: None if c is None else charts.to_unit(c, prm.unit))
        unit_lbl = f"°{prm.unit}"
        fig1 = await _render(charts.line_chart, hours, [("Feels-like", [conv(v) for v in prm_p.get("apparent_temperature_celsius", [])]),
                                         ("Wet-bulb", [conv(v) for v in prm_p.get("wet_bulb_temperature_celsius", [])])],
                                 y_label=unit_lbl)
        fig2 = await _render(charts.line_chart, hours, [("Relative humidity", prm_p.get("relative_humidity_percent", []))],
                                 y_label="%", size=(6.2, 2.0), y_limits=(0, 100))
        rows = [["Measure", "Value"],
                ["Reference temperature", f"{t(anchor['temperature_c'])} ({anchor['source']})"],
                [f"Peak feels-like ({s['peak_feels_like_hour_local']} local)", t(s["peak_feels_like_c"])],
                ["Heat index at that hour*", t(s["heat_index_at_peak_hour_c"])],
                ["Relative humidity (min–max)", f"{s['relative_humidity_pct']['min']:.0f}–{s['relative_humidity_pct']['max']:.0f} %"
                 if s["relative_humidity_pct"] else "Unavailable"],
                ["Precipitation (day total)", f"{s['precipitation_total_mm']} mm" if s["precipitation_total_mm"] is not None else "Unavailable"],
                ["Overall air-quality index (mean / peak)", f"{s['air_quality_index']['mean']} / {s['air_quality_index']['max']}"
                 if s["air_quality_index"] else "Unavailable"],
                ["Clear-sky solar GHI / DNI / DHI", " / ".join(str(s["clear_sky_solar_w_m2"][k]) for k in ("ghi", "dni", "dhi")) + " W/m²"
                 if s["clear_sky_solar_w_m2"] else "Unavailable"]]
        out = [p(title, "h2"), provenance("model"),
               p(f"Time zone: {s['timezone']}. Hourly values for {anchor['date']}.", "small"),
               table(rows, [3.0, 3.8]), Spacer(1, 6), image(fig1), image(fig2, 6.6),
               p("* Heat index: FortyGuard applies one reference temperature to every hour, so the series mostly follows "
                 "humidity; shown only at the peak feels-like hour.", "small")]
        if s["unavailable"]:
            out.append(p(f"Unavailable for this location: {', '.join(s['unavailable'])}.", "small"))
        return out

    async def _overview(self, prm: ReportParams, plan: dict):
        compact = await self.compact(prm.cache_key)
        t, d, bare = self._fmt(prm.unit)
        field = prm.metric if compact["date_time"].get("filter_type") != 1 else "average_temperature"
        a = analysis.analyse(compact, field)
        idx = compact["fields"].index(field)
        vals = [x[4 + idx] for x in compact["tiles"] if x[4 + idx] is not None]
        area_km2 = compact["n_tiles"] * (compact["granularity_m"] / 1000) ** 2
        title = f"Area Heat Overview — {prm.label}"
        mlabel = METRIC_LABEL.get(field, "Temperature")
        story = [p(title, "title"),
                 p(f"{self._period_text(compact['date_time'])} · ≈{area_km2:.0f} km² · {compact['n_tiles']:,} tiles of "
                   f"{compact['granularity_m']} m", "subtitle"), Spacer(1, 8),
                 p("Key figures", "h2"), provenance("measured"),
                 table(self._stats_rows(compact, t, d), [1.5, 1.35, 1.35, 1.35, 0.75, 0.75], (1, 2, 3, 4, 5)),
                 p("Map", "h2"),
                 image(await _render(charts.heat_map, compact["tiles"], idx, label=f"{mlabel} (°{prm.unit})",
                                       value_format=lambda v: bare(v), spots={"hot": a["hotspots"], "cool": a["coolspots"]},
                                       boundaries=a["data_boundaries"]), 5.8),
                 p(f"Colours are stretched to this map's range ({t(min(vals))} to {t(max(vals))}). H = hot spot, "
                   "C = cool spot; dashed lines mark possible data boundaries.", "small"),
                 keep(p("Temperature distribution", "h2"),
                      image(await _render(charts.histogram, [charts.to_unit(v, prm.unit) for v in vals], label=mlabel,
                                             unit_label=f"°{prm.unit}")))]
        story += [p("Hot and cool spots", "h2"), provenance("derived"),
                  p(f"Area mean {t(a['area_mean'])}; hot threshold (P90) {t(a['method']['hot_threshold'])}, cool "
                    f"threshold (P10) {t(a['method']['cool_threshold'])}.", "small")]
        story += self._quality_notes(a, d)
        if a["hotspots"]:
            story += [p("Hot spots", "h3"), table(self._spot_rows(a["hotspots"], "hot", t, d), [0.5, 1.5, 0.95, 0.75, 1.6, 1.5], (1, 2, 3))]
        if a["coolspots"]:
            story += [p("Cool spots", "h3"), table(self._spot_rows(a["coolspots"], "cool", t, d), [0.5, 1.5, 0.95, 0.75, 1.6, 1.5], (1, 2, 3))]
        if prm.latitude is not None and prm.longitude is not None:
            anchor, env, _ = await self.env_for(compact, prm.latitude, prm.longitude)
            if env:
                story += await self._env_section(f"Conditions at {prm.label}", env, anchor, prm, t)
            elif anchor:
                story.append(note("Environmental conditions at the selected place were not requested, so they are not "
                                  "included (available on request: 2,900 credits)."))
        story += self._methodology()
        return title, story

    async def _over_time(self, prm: ReportParams, plan: dict):
        t, d, bare = self._fmt(prm.unit)
        days = []
        for day in self._dates(prm):
            if day > utc_today() or day < date(2021, 1, 1):
                continue
            body = {"latitude": prm.latitude, "longitude": prm.longitude, "size_km": prm.size_km,
                    "date_time": {"start_date": day.isoformat(), "filter_type": 3}}
            key = AreaHeatmapRequest(**body).to_heatmap_request().cache_key()
            compact = await self.compact(key)
            if compact:
                days.append((day, compact))
        if not days:
            raise ValueError("No saved maps for these dates.")
        title = f"Heat Over Time — {prm.label}"

        def col(compact, f):
            i = compact["fields"].index(f)
            return [x[4 + i] for x in compact["tiles"] if x[4 + i] is not None]

        table_rows = [["Date", "Area mean (daily avg)", "Area mean (daily max)", "Area mean (daily min)", "Warmest tile (max)"]]
        series = {"min": [], "avg": [], "max": []}
        for day, c in days:
            avg, mx, mn = col(c, "average_temperature"), col(c, "max_temperature"), col(c, "min_temperature")
            series["avg"].append(statistics.fmean(avg))
            series["max"].append(statistics.fmean(mx))
            series["min"].append(statistics.fmean(mn))
            marker = " (target)" if day == prm.target_date else ""
            table_rows.append([f"{day.isoformat()}{marker}", t(statistics.fmean(avg)), t(statistics.fmean(mx)),
                               t(statistics.fmean(mn)), t(max(mx))])
        labels = [day.strftime("%b %d") for day, _ in days]
        u = prm.unit
        story = [p(title, "title"),
                 p(f"{days[0][0].isoformat()} to {days[-1][0].isoformat()} · {prm.size_km} × {prm.size_km} km area · "
                   f"target date {prm.target_date.isoformat()}", "subtitle"), Spacer(1, 6)]
        for n in plan.get("notes", []):
            story.append(note(n))
        story += [p("Daily summary", "h2"), provenance("measured"),
                  table(table_rows, [1.35, 1.45, 1.45, 1.45, 1.4], (1, 2, 3, 4)), Spacer(1, 6),
                  image(await _render(charts.line_chart, labels, [
                      ("Daily minimum (area mean)", [charts.to_unit(v, u) for v in series["min"]]),
                      ("Daily average (area mean)", [charts.to_unit(v, u) for v in series["avg"]]),
                      ("Daily maximum (area mean)", [charts.to_unit(v, u) for v in series["max"]]),
                  ], y_label=f"°{u}", size=(6.2, 2.8))),
                  p("Day-by-day maps (daily average, shared colour scale)", "h2"),
                  image(await _render(charts.small_multiples, [(lbl, c["tiles"]) for lbl, (_, c) in zip(labels, days, strict=True)],
                                               0, label=f"Daily average (°{u})", value_format=lambda v: bare(v)))]
        if len(days) >= 2:
            first, last = days[0], days[-1]
            cmp = analysis.compare(first[1], last[1], "average_temperature")
            if cmp["difference_tiles"]:
                story += [keep(p(f"Change from {first[0].isoformat()} to {last[0].isoformat()}", "h2"), provenance("derived"),
                               image(await _render(charts.heat_map, cmp["difference_tiles"], 0, label=f"Change in daily average (°{u})",
                                                     value_format=charts.signed_delta_format(
                                                         cmp["difference_stats"]["min"], cmp["difference_stats"]["max"], u),
                                                     diverging=True), 5.4),
                               p(f"Mean change {d(cmp['change']['mean'])} (per tile {d(cmp['difference_stats']['min'])} to "
                                 f"{d(cmp['difference_stats']['max'])}); {cmp['matched_tiles']:,} tiles matched one-to-one. "
                                 "Blue = cooler, red = warmer.", "small"))]
        # Same date in other saved years
        target = next((c for day, c in days if day == prm.target_date), None)
        if target:
            others = []
            for row in await self._jobs.heatmap_requests():
                pl = row["request_payload"] or {}
                dt = pl.get("date_time") or {}
                if (pl.get("polygon_aoi") == target["aoi"] and pl.get("analytic_type", "tcm") == "tcm"
                        and dt.get("filter_type") == 3 and dt.get("start_date", "")[5:] == prm.target_date.isoformat()[5:]
                        and dt.get("start_date") != prm.target_date.isoformat()):
                    other = await self.compact(row["cache_key"])
                    if other:
                        others.append((dt["start_date"], analysis.compare(other, target, "average_temperature")))
            if others:
                rows = [["Other year", "Its area mean", "Target-date area mean", "Change"]]
                for when, c in sorted(others):
                    rows.append([when, t(c["a"]["mean"]), t(c["b"]["mean"]), d(c["change"]["mean"])])
                story += [p("Same date in other saved years", "h2"), provenance("derived"),
                          table(rows, [1.4, 1.8, 1.9, 1.3], (1, 2, 3)),
                          p("Single dates compared; day-to-day weather varies, so this is not a long-term trend.", "small")]
        story += self._methodology(["Each day is a separate FortyGuard single-day map of the same grid-snapped area."])
        return title, story

    async def _hotspot_brief(self, prm: ReportParams, plan: dict):
        compact = await self.compact(prm.cache_key)
        t, d, bare = self._fmt(prm.unit)
        field = prm.metric if compact["date_time"].get("filter_type") != 1 else "average_temperature"
        a = analysis.analyse(compact, field)
        idx = compact["fields"].index(field)
        mlabel = METRIC_LABEL.get(field, "Temperature")
        title = f"Hotspot & Conditions Brief — {prm.label}"
        story = [p(title, "title"), p(f"{self._period_text(compact['date_time'])} · metric: {mlabel.lower()}", "subtitle"),
                 Spacer(1, 6), provenance("derived")]
        story += self._quality_notes(a, d)
        story += [image(await _render(charts.heat_map, compact["tiles"], idx, label=f"{mlabel} (°{prm.unit})", value_format=lambda v: bare(v),
                                        spots={"hot": a["hotspots"], "cool": a["coolspots"]},
                                        boundaries=a["data_boundaries"]), 5.6),
                  p("Ranked hot spots", "h2"),
                  table(self._spot_rows(a["hotspots"], "hot", t, d), [0.5, 1.5, 0.95, 0.75, 1.6, 1.5], (1, 2, 3))
                  if a["hotspots"] else p("No hot spots large enough to report."),
                  p("Ranked cool spots", "h2"),
                  table(self._spot_rows(a["coolspots"], "cool", t, d), [0.5, 1.5, 0.95, 0.75, 1.6, 1.5], (1, 2, 3))
                  if a["coolspots"] else p("No cool spots large enough to report.")]
        # Conditions at H1 and the selected place (if saved)
        compare_rows = [["Measure"]]
        envs = []
        if a["hotspots"]:
            h1 = a["hotspots"][0]["centroid"]
            anc, env, _ = await self.env_for(compact, h1["latitude"], h1["longitude"])
            if env:
                envs.append(("Hot spot H1", anc, env))
        if prm.latitude is not None and prm.longitude is not None:
            anc, env, _ = await self.env_for(compact, prm.latitude, prm.longitude)
            if env:
                envs.append((prm.label, anc, env))
        if envs:
            summaries = [(name, anc, summarise_env(env)) for name, anc, env in envs]
            compare_rows[0] += [name for name, _, _ in summaries]
            for label, fn in (("Reference temperature", lambda s, anc: t(anc["temperature_c"])),
                              ("Peak feels-like", lambda s, anc: f"{t(s['peak_feels_like_c'])} at {s['peak_feels_like_hour_local']}"),
                              ("Heat index at peak hour*", lambda s, anc: t(s["heat_index_at_peak_hour_c"])),
                              ("Relative humidity (min–max)", lambda s, anc: f"{s['relative_humidity_pct']['min']:.0f}–{s['relative_humidity_pct']['max']:.0f} %"
                               if s["relative_humidity_pct"] else "Unavailable"),
                              ("Air-quality index peak", lambda s, anc: str(s["air_quality_index"]["max"]) if s["air_quality_index"] else "Unavailable")):
                compare_rows.append([label] + [fn(s, anc) for _, anc, s in summaries])
            story += [p("Conditions comparison", "h2"), provenance("model"),
                      table(compare_rows, [2.2] + [4.6 / len(summaries)] * len(summaries)),
                      p("* Heat index uses one reference temperature for all hours; shown only at the peak hour. "
                        "env_params resolves on a coarse grid, so nearby points can share values.", "small")]
            name, anc, env = envs[0]
            story += await self._env_section(f"Hourly conditions at {name}", env, anc, prm, t)
        else:
            story.append(note("No environmental conditions have been requested for this map yet, so they are not included "
                              "(available on request: 2,900 credits per location)."))
        # Saved period analyses for this area
        periods = []
        for row in await self._jobs.heatmap_requests():
            pl = row["request_payload"] or {}
            if pl.get("polygon_aoi") == compact["aoi"] and pl.get("analytic_type") in ("exceedance", "persistence"):
                periods.append(row)
        if periods:
            rows = [["Analysis", "Period", "Threshold", "Min", "Mean", "Max"]]
            for row in periods:
                pl = row["request_payload"]
                c = await self.compact(row["cache_key"])
                if not c:
                    continue
                v = [x[4] for x in c["tiles"] if x[4] is not None]
                name = "Hours past threshold" if pl["analytic_type"] == "exceedance" else "Longest run past threshold"
                rows.append([name, self._period_text(pl["date_time"]), f"{pl.get('direction')} {t(pl.get('threshold'))}",
                             f"{min(v):.0f} h", f"{statistics.fmean(v):.1f} h", f"{max(v):.0f} h"])
            story += [p("Saved period analyses for this area", "h2"), provenance("measured"),
                      table(rows, [1.6, 1.5, 1.6, 0.6, 0.7, 0.6], (3, 4, 5))]
        story += self._methodology()
        return title, story
