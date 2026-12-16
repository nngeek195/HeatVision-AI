"use client";

import { CircleCheck, Loader2 } from "lucide-react";
import { Suspense, useEffect, useState } from "react";

import { Callout } from "@/components/analysis/hotspots-panel";
import { DateField, DateFieldFallback } from "@/components/date-field";
import { Provenance } from "@/components/provenance";
import { Button } from "@/components/ui/button";
import { Segmented } from "@/components/ui/segmented";
import {
  api, ApiError, type AnalyticType, type AreaRequest, type Comparison, type DryRun, type RelatedMap,
} from "@/lib/api";
import { describePeriod, layerFromComparison, layerFromCompact, type Layer } from "@/lib/layers";
import { useJob } from "@/lib/use-job";
import { formatSignedDelta, formatTempBoth, toCelsius, type TempUnit } from "@/lib/units";

const TYPES: { value: AnalyticType; label: string; needsThreshold: boolean }[] = [
  { value: "exceedance", label: "Hours above a temperature", needsThreshold: true },
  { value: "persistence", label: "Longest run above a temperature", needsThreshold: true },
  { value: "tcm", label: "Temperatures over the period", needsThreshold: false },
  { value: "time_of_measure", label: "Hour of daily peak (UTC)", needsThreshold: false },
];

function addDays(iso: string, days: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}
const daysBetween = (a: string, b: string) => (Date.parse(`${b}T00:00:00Z`) - Date.parse(`${a}T00:00:00Z`)) / 86_400_000;

/** Period analysis (one FortyGuard request covers up to 31 days) and date-to-date comparison. */
export function OverTimePanel({ base, baseKey, unit, onShowLayer, onSpent }: {
  base: { latitude: number; longitude: number; size_km: 4 | 8 | 10; date: string };
  baseKey: string; unit: TempUnit; onShowLayer: (layer: Layer) => void; onSpent: () => void;
}) {
  const month = base.date.slice(0, 7);
  const [start, setStart] = useState(`${month}-01`);
  const [end, setEnd] = useState(() => {
    const last = addDays(`${addDays(`${month}-01`, 32).slice(0, 7)}-01`, -1);
    return last;
  });
  const [type, setType] = useState<AnalyticType>("exceedance");
  const [thresholdInput, setThresholdInput] = useState(unit === "F" ? "104" : "40");
  const [direction, setDirection] = useState<"above" | "below">("above");
  const [related, setRelated] = useState<RelatedMap[] | null>(null);
  const [relatedVersion, setRelatedVersion] = useState(0);

  const needsThreshold = TYPES.find((t) => t.value === type)!.needsThreshold;
  const thresholdC = Math.round(toCelsius(Number(thresholdInput), unit) * 10) / 10;
  const span = daysBetween(start, end);
  const formError = !(span >= 1) ? "The end date must be after the start date."
    : span > 31 ? "A period can cover at most 31 days."
    : needsThreshold && !Number.isFinite(thresholdC) ? "Enter a temperature threshold."
    : null;
  const request: AreaRequest | null = formError ? null : {
    latitude: base.latitude, longitude: base.longitude, size_km: base.size_km,
    date_time: { start_date: start, end_date: end, filter_type: 4 },
    analytic_type: type,
    ...(needsThreshold ? { threshold: thresholdC, direction } : {}),
  };
  const requestKey = request ? JSON.stringify(request) : null;
  const [dry, setDry] = useState<{ key: string; data?: DryRun; error?: string } | null>(null);

  const showStored = (cacheKey: string, threshold?: number | null, dir?: string | null) =>
    api.tiles(cacheKey).then((c) => onShowLayer(layerFromCompact(c, threshold, dir)));

  const { job, running, start: startJob } = useJob((env) => {
    if (env.cache_key) showStored(env.cache_key, needsThreshold ? thresholdC : null, direction);
    setRelatedVersion((v) => v + 1);
    onSpent();
  });

  useEffect(() => {
    if (!request || !requestKey) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      api.dryRun(request, controller.signal)
        .then((data) => setDry({ key: requestKey, data }))
        .catch((err) => !controller.signal.aborted &&
          setDry({ key: requestKey, error: err instanceof ApiError ? err.message : "Check failed." }));
    }, 300);
    return () => { controller.abort(); clearTimeout(timer); };
    // request is derived from requestKey
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [requestKey]);

  useEffect(() => {
    let cancelled = false;
    api.related(baseKey).then((r) => !cancelled && setRelated(r)).catch(() => !cancelled && setRelated([]));
    return () => { cancelled = true; };
  }, [baseKey, relatedVersion]);

  const currentDry = dry?.key === requestKey ? dry : null;
  const savedAnalyses = (related ?? []).filter((r) => r.analytic_type !== "tcm" || r.date_time.filter_type === 4);
  const otherDates = (related ?? []).filter((r) => r.analytic_type === "tcm" && r.date_time.filter_type !== 4);

  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-col gap-3">
        <div className="flex items-start justify-between gap-3">
          <h3 className="font-display text-base font-semibold text-wine-700">Period analysis</h3>
          <Provenance kind="measured" />
        </div>
        <p className="text-sm text-ink-soft">One FortyGuard request summarises up to 31 days for this same area.</p>
        <div className="grid grid-cols-2 gap-3">
          <div className="flex flex-col gap-1.5">
            <label htmlFor="period-start" className="text-xs font-medium uppercase tracking-wide text-ink-soft">From</label>
            <Suspense fallback={<DateFieldFallback id="period-start" value={start} />}>
              <DateField id="period-start" value={start} onChange={setStart} />
            </Suspense>
          </div>
          <div className="flex flex-col gap-1.5">
            <label htmlFor="period-end" className="text-xs font-medium uppercase tracking-wide text-ink-soft">To</label>
            <Suspense fallback={<DateFieldFallback id="period-end" value={end} />}>
              <DateField id="period-end" value={end} onChange={setEnd} />
            </Suspense>
          </div>
        </div>
        <label className="flex flex-col gap-1.5">
          <span className="text-xs font-medium uppercase tracking-wide text-ink-soft">Show</span>
          <select value={type} onChange={(e) => setType(e.target.value as AnalyticType)}
                  className="h-10 rounded-full border border-line-strong bg-surface px-3 text-sm">
            {TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
          </select>
        </label>
        {needsThreshold && (
          <div className="grid grid-cols-2 gap-3">
            <label className="flex flex-col gap-1.5">
              <span className="text-xs font-medium uppercase tracking-wide text-ink-soft">Threshold (°{unit})</span>
              <input type="number" inputMode="decimal" step="0.5" value={thresholdInput}
                     onChange={(e) => setThresholdInput(e.target.value)}
                     className="h-10 rounded-full border border-line-strong bg-surface px-3 text-sm" />
            </label>
            <Segmented label="Direction" value={direction} onChange={setDirection}
                       options={[{ value: "above", label: "Above" }, { value: "below", label: "Below" }]} />
          </div>
        )}
        {needsThreshold && Number.isFinite(thresholdC) && (
          <p className="text-xs text-ink-soft">Sent to FortyGuard as {thresholdC} °C.</p>
        )}

        {formError ? <Callout tone="warning">{formError}</Callout>
          : running ? (
            <p className="flex items-center gap-2 rounded-lg border border-line bg-surface p-3 text-sm" aria-live="polite">
              <Loader2 aria-hidden className="size-4 animate-spin text-wine-700" /> FortyGuard is processing the period ({job?.status})…
            </p>
          ) : job?.status === "failed" ? <Callout tone="warning">{job.error ?? "The request failed."}</Callout>
          : !currentDry ? <p className="text-sm text-ink-soft">Checking…</p>
          : currentDry.error ? <Callout tone="warning">{currentDry.error}</Callout>
          : currentDry.data!.cached ? (
            <Button variant="secondary" onClick={() => showStored(currentDry.data!.cache_key, needsThreshold ? thresholdC : null, direction)}>
              <CircleCheck aria-hidden className="size-4" /> Saved — show on map (free)
            </Button>
          ) : (
            <div className="rounded-lg border border-line bg-surface p-4 text-sm shadow-[var(--shadow-card)]">
              <p className="text-ink-soft">
                Uses <strong className="text-ink">{currentDry.data!.estimated_credits.toLocaleString()}</strong> FortyGuard
                credits (today {currentDry.data!.daily_budget.spent_today_estimated.toLocaleString()} of{" "}
                {currentDry.data!.daily_budget.daily_cap.toLocaleString()}).
              </p>
              {currentDry.data!.daily_budget.within_cap
                ? <Button className="mt-3 w-full" onClick={() => startJob(() => api.generate(request!))}>Run period analysis</Button>
                : <Callout tone="warning">Today&apos;s credit limit has been reached.</Callout>}
            </div>
          )}

        {savedAnalyses.length > 0 && (
          <div>
            <h4 className="mt-2 text-xs font-medium uppercase tracking-wide text-ink-soft">Saved for this area · free</h4>
            <ul className="mt-1.5 flex flex-col gap-1.5">
              {savedAnalyses.map((r) => (
                <li key={r.cache_key}>
                  <button type="button" onClick={() => showStored(r.cache_key, r.threshold, r.direction)}
                          className="w-full rounded-lg border border-line bg-surface px-3 py-2 text-left text-sm hover:border-wine-500">
                    <span className="block text-ink">{TYPES.find((t) => t.value === r.analytic_type)?.label}
                      {r.threshold != null ? ` (${r.direction} ${formatTempBoth(r.threshold, unit)})` : ""}</span>
                    <span className="block text-xs text-ink-soft">{describePeriod(r.date_time)}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>

      <CompareSection baseKey={baseKey} otherDates={otherDates} unit={unit} onShowLayer={onShowLayer} loading={related === null} />
    </div>
  );
}

function CompareSection({ baseKey, otherDates, unit, onShowLayer, loading }: {
  baseKey: string; otherDates: RelatedMap[]; unit: TempUnit; onShowLayer: (layer: Layer) => void; loading: boolean;
}) {
  const [chosen, setChosen] = useState<string>("");
  const [field, setField] = useState("average_temperature");
  const [cmp, setCmp] = useState<{ key: string; data?: Comparison; error?: string } | null>(null);
  const cmpKey = chosen ? `${chosen}|${field}` : null;

  useEffect(() => {
    if (!chosen || !cmpKey) return;
    let cancelled = false;
    api.compare(chosen, baseKey, field)
      .then((data) => !cancelled && setCmp({ key: cmpKey, data }))
      .catch((err) => !cancelled && setCmp({ key: cmpKey, error: err instanceof ApiError ? err.message : "Comparison failed." }));
    return () => { cancelled = true; };
  }, [chosen, baseKey, field, cmpKey]);

  const current = cmp?.key === cmpKey ? cmp : null;

  return (
    <section className="flex flex-col gap-3">
      <div className="flex items-start justify-between gap-3">
        <h3 className="font-display text-base font-semibold text-wine-700">Compare with another date</h3>
        <Provenance kind="derived" />
      </div>
      {loading ? <p className="text-sm text-ink-soft">Looking for saved maps of this area…</p>
        : otherDates.length === 0 ? (
          <p className="text-sm text-ink-soft">
            No other saved dates for this exact area yet. Pick another date above the map and generate it; it will appear here.
          </p>
        ) : (
          <>
            <label className="flex flex-col gap-1.5">
              <span className="text-xs font-medium uppercase tracking-wide text-ink-soft">Earlier / other map</span>
              <select value={chosen} onChange={(e) => setChosen(e.target.value)}
                      className="h-10 rounded-full border border-line-strong bg-surface px-3 text-sm">
                <option value="">Choose a saved date…</option>
                {otherDates.map((r) => <option key={r.cache_key} value={r.cache_key}>{describePeriod(r.date_time)}</option>)}
              </select>
            </label>
            {chosen && (
              <Segmented label="Metric" value={field} onChange={setField}
                         options={[{ value: "average_temperature", label: "Average" }, { value: "max_temperature", label: "Maximum" },
                                   { value: "min_temperature", label: "Minimum" }]} />
            )}
            {current?.error && <Callout tone="warning">{current.error}</Callout>}
            {current?.data && (
              <div className="rounded-lg border border-line bg-surface p-4">
                <table className="w-full text-sm">
                  <thead><tr className="text-left text-xs text-ink-soft"><th className="py-1 font-medium" /><th className="py-1 text-right font-medium">Other</th><th className="py-1 text-right font-medium">This map</th><th className="py-1 text-right font-medium">Change</th></tr></thead>
                  <tbody className="divide-y divide-line font-mono tabular-nums">
                    {(["min", "mean", "max"] as const).map((k) => (
                      <tr key={k}>
                        <td className="py-1 font-sans text-ink-soft">{k === "mean" ? "Average" : k === "min" ? "Coolest tile" : "Warmest tile"}</td>
                        <td className="py-1 text-right">{formatTempBoth(current.data!.a[k], unit).split(" (")[0]}</td>
                        <td className="py-1 text-right">{formatTempBoth(current.data!.b[k], unit).split(" (")[0]}</td>
                        <td className="py-1 text-right">{formatSignedDelta(current.data!.change[k], unit)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <p className="mt-2 text-xs text-ink-soft">
                  {current.data.matched_tiles.toLocaleString()} tiles matched one-to-one. This compares two specific
                  periods; weather varies day to day, so a difference between two dates is not a long-term trend.
                </p>
                {current.data.matched_tiles > 0 && (
                  <Button variant="outline" size="sm" className="mt-3" onClick={() => onShowLayer(layerFromComparison(current.data!))}>
                    Show difference map
                  </Button>
                )}
              </div>
            )}
          </>
        )}
    </section>
  );
}
