"use client";

import { CircleCheck, Coins, FileDown, FileText, Loader2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { Callout } from "@/components/analysis/hotspots-panel";
import { Button } from "@/components/ui/button";
import { Segmented } from "@/components/ui/segmented";
import {
  api, ApiError, type ReportMeta, type ReportParams, type ReportPlan, type ReportTemplate, type ReportTemplateId,
} from "@/lib/api";
import { reportHref, runPaidItems, totalCredits } from "@/lib/paid";
import type { TempUnit } from "@/lib/units";

const FALLBACK_TEMPLATES: ReportTemplate[] = [
  { id: "overview", title: "Area Heat Overview", description: "Map, statistics, distribution, hot and cool spots." },
  { id: "over_time", title: "Heat Over Time", description: "This area across nearby days (historical dates only)." },
  { id: "hotspot_brief", title: "Hotspot & Conditions Brief", description: "Ranked spots and conditions at the hottest spot." },
];
const DAY_OPTIONS = [0, 1, 2, 3].map((n) => ({ value: n, label: String(n) }));

type Phase =
  | { kind: "idle" }
  | { kind: "running"; message: string }
  | { kind: "done"; report: ReportMeta }
  | { kind: "failed"; message: string };

/** Template-based PDF reports for the map on screen. Checking what is needed is free. */
export function ReportsPanel({ mapKey, label, place, sizeKm, date, metric, unit, onSpent }: {
  mapKey: string; label: string; place: { latitude: number; longitude: number } | null;
  sizeKm: 4 | 8 | 10; date: string; metric: string; unit: TempUnit; onSpent: () => void;
}) {
  const [templates, setTemplates] = useState<ReportTemplate[]>(FALLBACK_TEMPLATES);
  const [template, setTemplate] = useState<ReportTemplateId>("overview");
  const [daysBefore, setDaysBefore] = useState(3);
  const [daysAfter, setDaysAfter] = useState(0);
  const [withOptional, setWithOptional] = useState(false);
  const [plan, setPlan] = useState<{ key: string; data?: ReportPlan; error?: string } | null>(null);
  const [phase, setPhase] = useState<Phase>({ kind: "idle" });

  useEffect(() => {
    api.reportTemplates().then(setTemplates).catch(() => { /* keep the built-in descriptions */ });
  }, []);

  const params: ReportParams = useMemo(() => ({
    template, label: label || "Selected area", unit, cache_key: mapKey,
    metric: metric as ReportParams["metric"], size_km: sizeKm,
    ...(place ? { latitude: place.latitude, longitude: place.longitude } : {}),
    ...(template === "over_time" ? { target_date: date, days_before: daysBefore, days_after: daysAfter } : {}),
  }), [template, label, unit, mapKey, metric, sizeKm, place, date, daysBefore, daysAfter]);
  const paramsKey = JSON.stringify(params);

  // Free check: what does this report need, and what is already saved?
  useEffect(() => {
    let cancelled = false;
    api.reportPrepare(params)
      .then((data) => !cancelled && setPlan({ key: paramsKey, data }))
      .catch((err) => !cancelled && setPlan({ key: paramsKey,
        error: err instanceof ApiError ? err.message : "Could not check this report." }));
    return () => { cancelled = true; };
  }, [params, paramsKey]);

  const current = plan?.key === paramsKey ? plan : null;
  const data = current?.data;
  const toFetch = data ? [...data.missing_required, ...(withOptional ? data.missing_optional : [])] : [];
  const cost = totalCredits(toFetch);
  const busy = phase.kind === "running";

  async function build() {
    try {
      if (toFetch.length) {
        await runPaidItems(toFetch, (done, total) =>
          setPhase({ kind: "running", message: `Fetching data ${Math.min(done + 1, total)} of ${total}…` }));
        onSpent();
      }
      setPhase({ kind: "running", message: "Building the PDF…" });
      setPhase({ kind: "done", report: await api.reportGenerate(params) });
      // Saved data changed: refresh the plan so the button reflects it.
      api.reportPrepare(params).then((d) => setPlan({ key: paramsKey, data: d })).catch(() => {});
    } catch (err) {
      setPhase({ kind: "failed", message: err instanceof ApiError ? err.message : "The report could not be created." });
    }
  }

  const href = phase.kind === "done" ? reportHref(phase.report.url) : null;

  return (
    <div className="flex flex-col gap-4">
      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1.5 text-xs font-medium uppercase tracking-wide text-ink-soft">Report template</legend>
        {templates.map((t) => (
          <label key={t.id}
                 className={`flex cursor-pointer gap-3 rounded-lg border p-3 transition-colors has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-wine-500 ${template === t.id
                   ? "border-wine-500 bg-surface shadow-[var(--shadow-card)]" : "border-line bg-surface hover:border-line-strong"}`}>
            <input type="radio" name="report-template" value={t.id} checked={template === t.id} disabled={busy}
                   onChange={() => { setTemplate(t.id); setPhase({ kind: "idle" }); }}
                   className="mt-1 accent-[var(--wine-700)]" />
            <span>
              <span className="block text-sm font-medium text-ink">{t.title}</span>
              <span className="block text-xs text-ink-soft">{t.description}</span>
            </span>
          </label>
        ))}
      </fieldset>

      {template === "over_time" && (
        <div className="grid grid-cols-2 gap-3">
          <Segmented label="Days before" value={daysBefore} options={DAY_OPTIONS}
                     onChange={(n) => { setDaysBefore(n); setPhase({ kind: "idle" }); }} />
          <Segmented label="Days after" value={daysAfter} options={DAY_OPTIONS}
                     onChange={(n) => { setDaysAfter(n); setPhase({ kind: "idle" }); }} />
          <p className="col-span-2 text-xs text-ink-soft">
            Around {date}. Each day is a separate full-day map. Forecasts are not available: future days are skipped.
          </p>
        </div>
      )}

      <div className="rounded-lg border border-line bg-surface p-4 text-sm shadow-[var(--shadow-card)]" aria-live="polite">
        {!current && <p className="flex items-center gap-2 text-ink-soft"><Loader2 aria-hidden className="size-4 animate-spin" /> Checking saved data…</p>}
        {current?.error && <p role="alert" className="text-danger">{current.error}</p>}
        {data?.error && <p className="text-warning-ink">{data.error}</p>}
        {data && !data.error && (
          <div className="flex flex-col gap-2">
            {data.ready
              ? <p className="flex items-center gap-1.5 font-medium text-mint-700"><CircleCheck aria-hidden className="size-4" /> All required data is saved</p>
              : <p className="font-medium text-ink">Missing data</p>}
            {!!data.missing_required.length && (
              <ul className="list-disc pl-5 text-ink-soft">
                {data.missing_required.map((m) => <li key={m.label}>{m.label} · {m.credits.toLocaleString()} credits</li>)}
              </ul>
            )}
            {!!data.missing_optional.length && (
              <label className="flex items-start gap-2 text-ink-soft">
                <input type="checkbox" checked={withOptional} disabled={busy}
                       onChange={(e) => setWithOptional(e.target.checked)} className="mt-1 accent-[var(--wine-700)]" />
                <span>
                  Also include {data.missing_optional.map((m) => m.label.toLowerCase()).join(" and ")}{" "}
                  (+{totalCredits(data.missing_optional).toLocaleString()} credits). Otherwise the report says they were not requested.
                </span>
              </label>
            )}
            {data.notes.map((n) => <Callout key={n} tone="warning">{n}</Callout>)}
            <p className="flex items-center gap-1.5 text-ink-soft">
              <Coins aria-hidden className="size-3.5" />
              {cost > 0 ? <>Uses <strong className="text-ink">{cost.toLocaleString()}</strong> FortyGuard credits, then the PDF is free</> : "Free: built from saved data"}
            </p>
            <Button className="mt-1 w-full" onClick={build} disabled={busy}>
              {busy ? <Loader2 aria-hidden className="size-4 animate-spin" /> : <FileText aria-hidden className="size-4" />}
              {busy ? phase.message : cost > 0 ? `Fetch data and create report · ${cost.toLocaleString()} credits` : "Create PDF report"}
            </Button>
          </div>
        )}
      </div>

      {phase.kind === "failed" && <Callout tone="warning">{phase.message}</Callout>}
      {phase.kind === "done" && href && (
        <a href={href} target="_blank" rel="noopener"
           className="flex items-center gap-3 rounded-lg border border-mint-100 bg-mint-50 p-3 text-sm transition-colors hover:border-mint-700">
          <FileDown aria-hidden className="size-5 shrink-0 text-mint-700" />
          <span className="min-w-0">
            <span className="block truncate font-medium text-ink">{phase.report.title}</span>
            <span className="block text-xs text-ink-soft">PDF · {phase.report.pages} pages · {phase.report.size_kb} KB · download</span>
          </span>
        </a>
      )}
    </div>
  );
}
