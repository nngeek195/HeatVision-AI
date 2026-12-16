"use client";

import { CircleCheck, Loader2, Table2 } from "lucide-react";
import { useEffect, useState } from "react";
import { CartesianGrid, Legend as ChartLegend, Line, LineChart, Tooltip, XAxis, YAxis } from "recharts";

import { Callout } from "@/components/analysis/hotspots-panel";
import { Provenance } from "@/components/provenance";
import { Button } from "@/components/ui/button";
import { api, ApiError, type EnvDryRun, type EnvEnvelope, type EnvResult, type Spot } from "@/lib/api";
import { useJob } from "@/lib/use-job";
import { cToF, formatTemp, formatTempBoth, type TempUnit } from "@/lib/units";

// Dataviz categorical slots 1 and 2 (fixed order, never cycled).
const SERIES_1 = "#257de0";
const SERIES_2 = "#f47230";

const AIR_QUALITY: [string, string][] = [
  ["air_quality:idx", "Overall air-quality index"],
  ["air_quality_pm2p5:idx", "PM2.5 index"],
  ["air_quality_pm10:idx", "PM10 index"],
  ["air_quality_o3:idx", "Ozone (O₃) index"],
  ["air_quality_no2:idx", "NO₂ index"],
  ["air_quality_so2:idx", "SO₂ index"],
  ["aqi_us_co", "CO (US AQI)"],
];

type Point = { id: string; label: string; latitude: number; longitude: number };
type DryState = { key: string; data?: EnvDryRun; error?: string };

/** Environmental conditions (FortyGuard env_params) at the area centre or a hot/cool spot. */
export function EnvironmentPanel({ mapKey, centre, hotspots, coolspots, unit, onSpent }: {
  mapKey: string; centre: { latitude: number; longitude: number; label: string };
  hotspots: Spot[]; coolspots: Spot[]; unit: TempUnit; onSpent: () => void;
}) {
  const points: Point[] = [
    { id: "centre", label: centre.label, latitude: centre.latitude, longitude: centre.longitude },
    ...hotspots.map((s) => ({ id: `H${s.rank}`, label: `Hot spot H${s.rank}`, ...s.centroid })),
    ...coolspots.map((s) => ({ id: `C${s.rank}`, label: `Cool spot C${s.rank}`, ...s.centroid })),
  ];
  const [pointId, setPointId] = useState("centre");
  const point = points.find((p) => p.id === pointId) ?? points[0];
  const requestKey = `${mapKey}|${point.latitude}|${point.longitude}`;
  const [dry, setDry] = useState<DryState | null>(null);
  const [result, setResult] = useState<{ key: string; env: EnvEnvelope } | null>(null);
  const [showTable, setShowTable] = useState(false);
  const { job, running, start } = useJob(() => {
    api.environment(mapKey, point).then((env) => setResult({ key: requestKey, env }));
    onSpent();
  });

  // Free check whenever the point changes; saved results load automatically.
  useEffect(() => {
    let cancelled = false;
    const target = { latitude: point.latitude, longitude: point.longitude };
    api.envDryRun(mapKey, target)
      .then((data) => {
        if (cancelled) return;
        setDry({ key: requestKey, data });
        if (data.cached) {
          api.environment(mapKey, target).then((env) => !cancelled && setResult({ key: requestKey, env }));
        }
      })
      .catch((err) => !cancelled && setDry({ key: requestKey, error: err instanceof ApiError ? err.message : "Check failed." }));
    return () => { cancelled = true; };
  }, [mapKey, point.latitude, point.longitude, requestKey]);

  const currentDry = dry?.key === requestKey ? dry : null;
  const env = result?.key === requestKey ? result.env : null;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm text-ink-soft">
          Hourly conditions from FortyGuard&apos;s environmental model for the map&apos;s date. Choose where:
        </p>
        <Provenance kind="model" />
      </div>
      <label className="flex flex-col gap-1.5">
        <span className="text-xs font-medium uppercase tracking-wide text-ink-soft">Location</span>
        <select value={pointId} onChange={(e) => setPointId(e.target.value)}
                className="h-10 rounded-full border border-line-strong bg-surface px-3 text-sm">
          {points.map((p) => <option key={p.id} value={p.id}>{p.label}</option>)}
        </select>
      </label>

      {!env && (
        <CostCard dry={currentDry} running={running} jobStatus={job?.status} jobError={job?.error}
                  onGenerate={() => start(() => api.environment(mapKey, point))} />
      )}

      {env?.result && <EnvResultView env={env} result={env.result} unit={unit}
                                     showTable={showTable} onToggleTable={() => setShowTable((v) => !v)} />}
    </div>
  );
}

function CostCard({ dry, running, jobStatus, jobError, onGenerate }: {
  dry: DryState | null; running: boolean; jobStatus?: string; jobError?: string | null; onGenerate: () => void;
}) {
  if (running) {
    return (
      <p className="flex items-center gap-2 rounded-lg border border-line bg-surface p-3 text-sm" aria-live="polite">
        <Loader2 aria-hidden className="size-4 animate-spin text-wine-700" /> Requesting environmental data ({jobStatus})…
      </p>
    );
  }
  if (jobStatus === "failed") return <Callout tone="warning">{jobError ?? "The request failed."}</Callout>;
  if (!dry) return <p className="text-sm text-ink-soft">Checking…</p>;
  if (dry.error) return <Callout tone="warning">{dry.error}</Callout>;
  const d = dry.data!;
  if (d.cached) {
    return (
      <p className="flex items-center gap-2 rounded-lg bg-mint-50 p-3 text-sm text-mint-700">
        <CircleCheck aria-hidden className="size-4" /> Saved result found — loading (free).
      </p>
    );
  }
  return (
    <div className="rounded-lg border border-line bg-surface p-4 text-sm shadow-[var(--shadow-card)]">
      <p className="text-ink-soft">
        Uses <strong className="text-ink">{d.estimated_credits.toLocaleString()}</strong> FortyGuard credits (today{" "}
        {d.daily_budget.spent_today_estimated.toLocaleString()} of {d.daily_budget.daily_cap.toLocaleString()}). Reference
        temperature: {d.anchor.temperature_c.toFixed(2)} °C, the {d.anchor.source} at this location.
      </p>
      {d.daily_budget.within_cap
        ? <Button className="mt-3 w-full" onClick={onGenerate}>Get environmental conditions</Button>
        : <Callout tone="warning">Today&apos;s credit limit has been reached.</Callout>}
    </div>
  );
}

function stat(values: (number | null)[] | undefined) {
  const v = (values ?? []).filter((x): x is number => typeof x === "number");
  if (!v.length) return null;
  return { min: Math.min(...v), max: Math.max(...v), mean: v.reduce((a, b) => a + b, 0) / v.length, sum: v.reduce((a, b) => a + b, 0) };
}

function EnvResultView({ env, result, unit, showTable, onToggleTable }: {
  env: EnvEnvelope; result: EnvResult; unit: TempUnit; showTable: boolean; onToggleTable: () => void;
}) {
  const loc = result.locations[0];
  const p = loc.parameters;
  const hours = result.metadata.timestamps.map((t) => t.slice(11, 16));
  const conv = (c: number | null) => (c == null ? null : unit === "F" ? cToF(c) : c);
  const rows = hours.map((h, i) => ({
    hour: h,
    apparent: conv(p.apparent_temperature_celsius?.[i] ?? null),
    wetbulb: conv(p.wet_bulb_temperature_celsius?.[i] ?? null),
    humidity: p.relative_humidity_percent?.[i] ?? null,
  }));
  const apparent = p.apparent_temperature_celsius ?? [];
  const peakIdx = apparent.reduce<number>((best, v, i) => (v != null && (best < 0 || v > (apparent[best] ?? -Infinity)) ? i : best), -1);
  const heatAtPeak = peakIdx >= 0 ? p.heat_index_celsius?.[peakIdx] ?? null : null;
  const precip = stat(p.precipitation_mm);
  const cloud = stat(p.cloud_cover_octas);
  const solar = loc.solar_irradiance?.clear_sky;
  const unavailable = Object.entries(p).filter(([, v]) => Array.isArray(v) && v.every((x) => x == null)).map(([k]) => k);
  const tz = `${result.metadata.timezone} (UTC${result.metadata.timezone_offset_hours >= 0 ? "+" : ""}${result.metadata.timezone_offset_hours})`;

  return (
    <div className="flex flex-col gap-4">
      <p className="text-xs text-ink-soft">
        {env.anchor ? <>Reference temperature {formatTempBoth(env.anchor.temperature_c, unit)} ({env.anchor.source}). </> : null}
        Times are local: {tz}. FortyGuard resolves these values on a coarse (~km) grid, so nearby points can share them.
      </p>

      <figure>
        <figcaption className="text-xs font-medium text-ink">Feels-like and wet-bulb temperature by hour (°{unit})</figcaption>
        <LineChart responsive data={rows} style={{ width: "100%", height: 190 }} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
          <CartesianGrid stroke="#e7e3e4" vertical={false} />
          <XAxis dataKey="hour" interval={5} tick={{ fontSize: 11, fill: "#4f5f69" }} stroke="#c9c4c6" />
          <YAxis tick={{ fontSize: 11, fill: "#4f5f69" }} stroke="#c9c4c6" domain={["auto", "auto"]} width={44} />
          <Tooltip formatter={(v) => (typeof v === "number" ? `${v.toFixed(1)} °${unit}` : "—")} />
          <ChartLegend wrapperStyle={{ fontSize: 12 }} />
          <Line type="monotone" dataKey="apparent" name="Feels-like" stroke={SERIES_1} strokeWidth={2} dot={false} activeDot={{ r: 4 }} />
          <Line type="monotone" dataKey="wetbulb" name="Wet-bulb" stroke={SERIES_2} strokeWidth={2} dot={false} activeDot={{ r: 4 }} />
        </LineChart>
      </figure>

      <figure>
        <figcaption className="text-xs font-medium text-ink">Relative humidity by hour (%)</figcaption>
        <LineChart responsive data={rows} style={{ width: "100%", height: 150 }} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
          <CartesianGrid stroke="#e7e3e4" vertical={false} />
          <XAxis dataKey="hour" interval={5} tick={{ fontSize: 11, fill: "#4f5f69" }} stroke="#c9c4c6" />
          <YAxis tick={{ fontSize: 11, fill: "#4f5f69" }} stroke="#c9c4c6" domain={[0, 100]} width={44} />
          <Tooltip formatter={(v) => (typeof v === "number" ? `${v.toFixed(0)} %` : "—")} />
          <Line type="monotone" dataKey="humidity" name="Relative humidity" stroke={SERIES_1} strokeWidth={2} dot={false} activeDot={{ r: 4 }} />
        </LineChart>
      </figure>

      <dl className="grid grid-cols-2 gap-2 text-sm">
        <Fact label={`Peak feels-like (${hours[peakIdx] ?? "—"})`} value={formatTemp(apparent[peakIdx] ?? null, unit)} />
        <Fact label="Heat index at that hour*" value={formatTemp(heatAtPeak, unit)} />
        <Fact label="Precipitation (day total)" value={precip ? `${precip.sum.toFixed(1)} mm` : "Unavailable"} />
        <Fact label="Cloud cover (min–max)*" value={cloud ? `${cloud.min}–${cloud.max}` : "Unavailable"} />
        <Fact label="Clear-sky solar (GHI)" value={solar ? `${solar.ghi} W/m²` : "Unavailable"} />
        <Fact label="Clear-sky solar (DNI / DHI)" value={solar ? `${solar.dni} / ${solar.dhi} W/m²` : "Unavailable"} />
      </dl>

      <section>
        <h3 className="text-xs font-medium uppercase tracking-wide text-ink-soft">Air quality (FortyGuard indices, daily)</h3>
        <table className="mt-1.5 w-full text-sm">
          <thead><tr className="text-left text-xs text-ink-soft"><th className="py-1 font-medium">Index</th><th className="py-1 text-right font-medium">Mean</th><th className="py-1 text-right font-medium">Peak</th></tr></thead>
          <tbody className="divide-y divide-line">
            {AIR_QUALITY.map(([key, label]) => {
              const s = stat(p[key]);
              return (
                <tr key={key}>
                  <td className="py-1 text-ink">{label}</td>
                  <td className="py-1 text-right font-mono tabular-nums">{s ? s.mean.toFixed(1) : "—"}</td>
                  <td className="py-1 text-right font-mono tabular-nums">{s ? s.max.toFixed(1) : "Unavailable"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </section>

      <div className="flex flex-col gap-1.5 text-xs leading-5 text-ink-soft">
        <p>* <strong>Heat index</strong>: FortyGuard applies one reference temperature to every hour, so its heat-index
          series mostly follows humidity (it can peak overnight). It is shown only at the hour of peak feels-like
          temperature, where it is meaningful.</p>
        {cloud && cloud.max > 8 ? (
          <p>* <strong>Cloud cover</strong> is reported as <code>cloud_cover_octas</code>, but values here exceed 8 (up to{" "}
            {cloud.max}), which suggests a percentage; the unit is unconfirmed, so raw values are shown.</p>
        ) : (
          <p>* <strong>Cloud cover</strong> in octas: eighths of the sky covered (0 = clear, 8 = overcast).</p>
        )}
        {unavailable.length > 0 && <p><strong>Unavailable here:</strong> {unavailable.join(", ")} (returned empty).</p>}
      </div>

      <Button variant="outline" size="sm" onClick={onToggleTable} aria-expanded={showTable}>
        <Table2 aria-hidden className="size-4" /> {showTable ? "Hide" : "Show"} hourly table
      </Button>
      {showTable && (
        <div className="max-h-72 overflow-auto rounded-lg border border-line">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-blush-50 text-left text-ink-soft">
              <tr><th className="px-2 py-1">Hour</th><th className="px-2 py-1 text-right">Feels-like</th><th className="px-2 py-1 text-right">Wet-bulb</th><th className="px-2 py-1 text-right">RH %</th></tr>
            </thead>
            <tbody className="divide-y divide-line font-mono tabular-nums">
              {rows.map((r) => (
                <tr key={r.hour}>
                  <td className="px-2 py-1">{r.hour}</td>
                  <td className="px-2 py-1 text-right">{r.apparent?.toFixed(1) ?? "—"}</td>
                  <td className="px-2 py-1 text-right">{r.wetbulb?.toFixed(1) ?? "—"}</td>
                  <td className="px-2 py-1 text-right">{r.humidity?.toFixed(0) ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md bg-blush-50 px-3 py-2">
      <dt className="text-xs text-ink-soft">{label}</dt>
      <dd className="font-mono tabular-nums text-ink">{value}</dd>
    </div>
  );
}
