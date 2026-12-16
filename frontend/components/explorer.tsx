"use client";

import { CircleCheck, Coins, Flame, Loader2, Sparkles, TriangleAlert } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";

import { EnvironmentPanel } from "@/components/analysis/environment-panel";
import { Callout, HotspotsPanel } from "@/components/analysis/hotspots-panel";
import { OverTimePanel } from "@/components/analysis/over-time-panel";
import { ChatPanel } from "@/components/assistant/chat-panel";
import { DateField, DateFieldFallback } from "@/components/date-field";
import type { SpotRef } from "@/components/heat-map";
import { Provenance } from "@/components/provenance";
import { Legend } from "@/components/legend";
import { SearchBox, type Selection } from "@/components/search-box";
import { ReportsPanel } from "@/components/reports/reports-panel";
import { SummaryPanel } from "@/components/summary-panel";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Segmented } from "@/components/ui/segmented";
import {
  api, ApiError, type Analysis, type AreaRequest, type ChatContext, type CompactHeatmap, type Credits,
  type DateTimeSpec, type DryRun, type JobEnvelope, type ShowcaseArea, type UiAction,
} from "@/lib/api";
import type { Layer } from "@/lib/layers";
import { columnStats } from "@/lib/geo";
import {
  formatDate, formatDelta, formatHours, formatSignedDelta, formatTemp, formatTempBoth, formatUtcHour, type TempUnit,
} from "@/lib/units";

const HeatMap = dynamic(() => import("@/components/heat-map"), {
  ssr: false,
  loading: () => <div className="h-full w-full animate-pulse bg-blush-100" aria-label="Loading map" />,
});

const DEFAULT_DATE = "2025-07-15"; // the showcase date: those maps load for free
const HOURS = Array.from({ length: 24 }, (_, h) => `${String(h).padStart(2, "0")}:00`);
const METRICS = [
  { field: "average_temperature", label: "Daily average" },
  { field: "max_temperature", label: "Daily maximum" },
  { field: "min_temperature", label: "Daily minimum" },
];

type Params = { selection: Selection | null; sizeKm: 4 | 8 | 10; date: string; mode: "day" | "hour"; hour: string };
type DryState = { key: string; data?: DryRun; error?: string };
type JobState = { key: string; id: string | null; status: string; error?: string | null };
type Loaded = { cacheKey: string; heatmap: CompactHeatmap; title: string };

function toRequest(p: Params): AreaRequest | null {
  if (!p.selection) return null;
  const date_time: DateTimeSpec = p.mode === "day"
    ? { start_date: p.date, filter_type: 3 }
    : { start_date: p.date, filter_type: 1, start_time: p.hour };
  return { latitude: p.selection.latitude, longitude: p.selection.longitude, size_km: p.sizeKm, date_time };
}

export function Explorer() {
  const [params, setParams] = useState<Params>({
    selection: null, sizeKm: 8, date: DEFAULT_DATE, mode: "day", hour: "15:00",
  });
  const [unit, setUnit] = useState<TempUnit>("F");
  const [dry, setDry] = useState<DryState | null>(null);
  const [job, setJob] = useState<JobState | null>(null);
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [tilesError, setTilesError] = useState<string | null>(null);
  const [metric, setMetric] = useState(METRICS[0].field);
  const [showcase, setShowcase] = useState<ShowcaseArea[] | null>(null);
  const [credits, setCredits] = useState<Credits | null>(null);
  const [bootError, setBootError] = useState<string | null>(null);
  const [tab, setTab] = useState<"summary" | "hotspots" | "environment" | "time" | "reports">("summary");
  const [chatOpen, setChatOpen] = useState(false);
  const chatButton = useRef<HTMLButtonElement>(null);
  const closeChat = useCallback(() => {
    setChatOpen(false);
    requestAnimationFrame(() => chatButton.current?.focus()); // return focus to the opener
  }, []);
  const [analysis, setAnalysis] = useState<{ key: string; data?: Analysis; error?: string } | null>(null);
  const [selectedSpot, setSelectedSpot] = useState<SpotRef | null>(null);
  const [focus, setFocus] = useState<[number, number, number, number] | null>(null);
  const [overlay, setOverlay] = useState<Layer | null>(null);

  const request = useMemo(() => toRequest(params), [params]); // stable identity for the dry-run effect
  const requestKey = request ? JSON.stringify(request) : null;
  const title = params.selection?.label.split(",").slice(0, 2).join(",") ?? "";

  const refreshCredits = useCallback(async () => {
    try {
      setCredits(await api.credits());
    } catch {
      /* the indicator simply stays hidden */
    }
  }, []);

  // Initial data: showcase list and credit status (state set in promise callbacks).
  useEffect(() => {
    api.showcase()
      .then(setShowcase)
      .catch((err) => setBootError(err instanceof ApiError ? err.message : "Could not load showcase maps."));
    api.credits().then(setCredits).catch(() => { /* indicator stays hidden */ });
  }, []);

  const loadingKey = useRef<string | null>(null);
  const applyTiles = useCallback((cacheKey: string, heatmap: CompactHeatmap, mapTitle: string) => {
    setLoaded({ cacheKey, heatmap, title: mapTitle });
    setMetric(METRICS[0].field);
    setTilesError(null);
  }, []);
  const loadTiles = useCallback(async (cacheKey: string, mapTitle: string) => {
    try {
      applyTiles(cacheKey, await api.tiles(cacheKey), mapTitle);
    } catch (err) {
      setTilesError(err instanceof ApiError ? err.message : "Could not load the map tiles.");
    }
  }, [applyTiles]);

  // Free dry run whenever the request changes: is it cached, and what would it cost?
  useEffect(() => {
    if (!request || !requestKey) return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const data = await api.dryRun(request, controller.signal);
        setDry({ key: requestKey, data });
      } catch (err) {
        if (!controller.signal.aborted) {
          setDry({ key: requestKey, error: err instanceof ApiError ? err.message : "Could not check this area." });
        }
      }
    }, 300);
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [request, requestKey]);

  const currentDry = dry && dry.key === requestKey ? dry : null;
  const currentJob = job && job.key === requestKey ? job : null;

  // Saved maps load automatically (free).
  const autoLoadKey = currentDry?.data?.cached && loaded?.cacheKey !== currentDry.data.cache_key
    ? currentDry.data.cache_key : null;
  useEffect(() => {
    if (!autoLoadKey || loadingKey.current === autoLoadKey) return;
    loadingKey.current = autoLoadKey;
    api.tiles(autoLoadKey)
      .then((heatmap) => applyTiles(autoLoadKey, heatmap, title))
      .catch((err) => setTilesError(err instanceof ApiError ? err.message : "Could not load the map tiles."))
      .finally(() => { loadingKey.current = null; });
  }, [autoLoadKey, applyTiles, title]);

  // Poll a running job until it finishes.
  useEffect(() => {
    if (!job?.id || !["pending", "submitted", "processing"].includes(job.status)) return;
    const timer = setInterval(async () => {
      try {
        const env = await api.job(job.id!);
        setJob((j) => (j && j.id === env.job_id ? { ...j, status: env.status, error: env.error } : j));
        if (env.status === "completed" && env.cache_key) {
          await loadTiles(env.cache_key, title);
          refreshCredits();
        }
      } catch {
        /* transient: try again on the next tick */
      }
    }, 3000);
    return () => clearInterval(timer);
  }, [job, loadTiles, refreshCredits, title]);

  function update(patch: Partial<Params>) {
    setParams((p) => ({ ...p, ...patch }));
    // A different area/time: clear the old map so it is never mistaken for the new
    // choice. A saved map for the new choice reloads automatically (free).
    setLoaded(null);
    setTilesError(null);
    setOverlay(null);
    setSelectedSpot(null);
    setFocus(null);
    setTab("summary");
  }

  async function generate() {
    if (!request || !requestKey) return;
    setJob({ key: requestKey, id: null, status: "submitting" });
    try {
      const env: JobEnvelope = await api.generate(request);
      setJob({ key: requestKey, id: env.job_id, status: env.status, error: env.error });
      if (env.status === "completed" && env.cache_key) await loadTiles(env.cache_key, title);
    } catch (err) {
      setJob({ key: requestKey, id: null, status: "failed",
        error: err instanceof ApiError ? err.message : "Could not start the map." });
    }
  }

  function openShowcase(area: ShowcaseArea) {
    update({
      selection: { latitude: area.latitude, longitude: area.longitude, label: `${area.city}, ${area.state}` },
      sizeKm: area.size_km as 4 | 8 | 10, date: area.date, mode: "day",
    });
  }

  // Metric handling: single-hour maps carry one value per tile.
  const heatmap = loaded?.heatmap ?? null;
  const isHourly = heatmap?.date_time.filter_type === 1;
  const metricOptions = isHourly
    ? [{ field: "average_temperature", label: `Temperature at ${heatmap!.date_time.filter_type === 1 ? heatmap!.date_time.start_time : ""}` }]
    : METRICS;
  const activeMetric = metricOptions.find((m) => m.field === metric) ?? metricOptions[0];
  const stats = heatmap ? columnStats(heatmap.tiles, heatmap.fields.indexOf(activeMetric.field)) : null;
  const previewAoi = currentDry?.data?.aoi ?? null;
  const showingCurrent = !!heatmap && !!currentDry?.data && heatmap.cache_key === currentDry.data.cache_key;

  // Derived hot/cool spots for the current map and metric (free; computed by the backend from stored tiles).
  const analysisKey = heatmap ? `${heatmap.cache_key}|${activeMetric.field}` : null;
  useEffect(() => {
    if (!heatmap || !analysisKey) return;
    let cancelled = false;
    api.analysis(heatmap.cache_key, activeMetric.field)
      .then((data) => !cancelled && setAnalysis({ key: analysisKey, data }))
      .catch((err) => !cancelled && setAnalysis({ key: analysisKey,
        error: err instanceof ApiError ? err.message : "Analysis failed." }));
    return () => { cancelled = true; };
  }, [heatmap, activeMetric.field, analysisKey]);
  const currentAnalysis = analysis?.key === analysisKey ? analysis : null;

  // What the map shows: the base temperature map, or an analysis layer on top of it.
  const fmtTemp = (v: number | null) => formatTempBoth(v, unit);
  const layerFormat = (kind: Layer["kind"]) => (v: number | null) =>
    kind === "hours" ? formatHours(v) : kind === "hour_of_day" ? formatUtcHour(v)
      : kind === "difference" ? formatSignedDelta(v, unit) : formatTempBoth(v, unit);
  const shown = overlay
    ? { data: overlay.data, field: overlay.field, label: overlay.fieldLabel, scale: overlay.scale,
        format: layerFormat(overlay.kind) }
    : heatmap
      ? { data: { tiles: heatmap.tiles, fields: heatmap.fields, bounds: heatmap.bounds }, field: activeMetric.field,
          label: activeMetric.label, scale: "sequential" as const, format: fmtTemp }
      : null;
  const shownStats = shown ? columnStats(shown.data.tiles, shown.data.fields.indexOf(shown.field)) : null;
  const shownRange = shownStats ? { min: shownStats.min, max: shownStats.max } : null;
  const spotsOnMap = !overlay && tab === "hotspots" && currentAnalysis?.data
    ? { hot: currentAnalysis.data.hotspots, cool: currentAnalysis.data.coolspots } : null;
  const boundariesOnMap = !overlay && tab === "hotspots" ? currentAnalysis?.data?.data_boundaries ?? null : null;
  // Environmental conditions default to the place the user chose (if it lies on the map), else the map centre.
  const sel = params.selection;
  const mapCentre = heatmap
    ? (sel && sel.longitude >= heatmap.bounds[0] && sel.longitude <= heatmap.bounds[2]
        && sel.latitude >= heatmap.bounds[1] && sel.latitude <= heatmap.bounds[3]
      ? { latitude: sel.latitude, longitude: sel.longitude, label: "Selected place" }
      : { latitude: (heatmap.bounds[1] + heatmap.bounds[3]) / 2,
          longitude: (heatmap.bounds[0] + heatmap.bounds[2]) / 2, label: "Map centre" })
    : null;

  // What the assistant knows about the screen (sent with each message; no storage on the server).
  const chatContext: ChatContext = {
    unit,
    ...(heatmap && loaded ? { map: { cache_key: heatmap.cache_key, label: loaded.title || "Selected area",
                                     date_time: heatmap.date_time, size_km: params.sizeKm } } : {}),
    ...(sel ? { selection: { latitude: sel.latitude, longitude: sel.longitude, label: sel.label } } : {}),
  };

  /** Apply a UI action from the assistant (show a saved map, open a tab, highlight a spot). */
  function applyUiAction(action: UiAction) {
    if (action.type === "show_area") {
      update({
        selection: { latitude: action.latitude, longitude: action.longitude, label: action.label },
        sizeKm: action.size_km, date: action.date,
        ...(action.hour ? { mode: "hour" as const, hour: action.hour.slice(0, 5) } : { mode: "day" as const }),
      });
    } else if (action.type === "open_tab") {
      setTab(action.tab);
    } else {
      setTab("hotspots");
      selectSpot({ kind: action.kind, rank: action.rank });
    }
  }

  function selectSpot(ref: SpotRef) {
    const list = ref.kind === "hot" ? currentAnalysis?.data?.hotspots : currentAnalysis?.data?.coolspots;
    const spot = list?.find((s) => s.rank === ref.rank);
    setSelectedSpot(ref);
    if (spot) setFocus(spot.bounds);
  }

  return (
    <div className="flex min-h-dvh flex-col lg:h-dvh lg:flex-row">
      {/* Map */}
      <div className="relative order-1 h-[58dvh] lg:order-2 lg:h-auto lg:flex-1">
        <HeatMap
          data={shown?.data ?? null}
          field={shown?.field ?? "average_temperature"}
          fieldLabel={shown?.label ?? ""}
          range={shownRange}
          scale={shown?.scale ?? "sequential"}
          formatValue={shown?.format ?? fmtTemp}
          previewAoi={showingCurrent ? null : previewAoi}
          spots={spotsOnMap}
          selectedSpot={selectedSpot}
          boundaries={boundariesOnMap}
          focus={focus}
          onSpotClick={(ref) => { setTab("hotspots"); selectSpot(ref); }}
        />
        {shown && shownRange && (
          <div className="absolute bottom-8 left-3 z-10 lg:bottom-6 lg:left-6">
            <Legend
              label={shown.label}
              min={shownRange.min}
              max={shownRange.max}
              scale={shown.scale}
              format={(v) => (overlay?.kind === "hours" ? formatHours(v) : overlay?.kind === "hour_of_day"
                ? formatUtcHour(v) : overlay?.kind === "difference" ? formatSignedDelta(v, unit) : formatTemp(v, unit, 2))}
              spread={overlay?.kind === "hours" || overlay?.kind === "hour_of_day" ? undefined
                : `spread ${formatDelta(shownRange.max - shownRange.min, unit)}`}
            />
          </div>
        )}
        {!chatOpen && (
          <Button
            ref={chatButton}
            variant="secondary"
            size="lg"
            className="fixed bottom-4 right-4 z-20 shadow-[var(--shadow-float)] lg:absolute lg:bottom-6 lg:right-6"
            onClick={() => setChatOpen(true)}
          >
            <Sparkles aria-hidden className="size-4" /> Ask HeatVision
          </Button>
        )}
        <ChatPanel open={chatOpen} onClose={closeChat} context={chatContext}
                   onUiAction={applyUiAction} onSpent={refreshCredits} />
      </div>

      {/* Panel */}
      <aside className="order-2 flex w-full flex-col gap-5 overflow-y-auto border-line bg-canvas px-5 py-6 lg:order-1 lg:w-[26rem] lg:shrink-0 lg:border-r">
        <header className="flex items-start justify-between gap-3">
          <div>
            <p className="flex items-center gap-1.5 text-xs font-medium uppercase tracking-[0.18em] text-wine-500">
              <Flame aria-hidden className="size-3.5" /> Urban temperature intelligence
            </p>
            <h1 className="font-display text-3xl font-semibold tracking-tight text-wine-700">HeatVision</h1>
          </div>
          <Segmented
            label="Units"
            value={unit}
            onChange={setUnit}
            options={[{ value: "F", label: "°F" }, { value: "C", label: "°C" }]}
            className="w-28"
          />
        </header>

        <SearchBox onSelect={(selection) => update({ selection })} />

        <div className="grid grid-cols-1 gap-4">
          <Segmented
            label="Area size"
            value={params.sizeKm}
            onChange={(sizeKm) => update({ sizeKm })}
            options={[
              { value: 4, label: "4 km", hint: "16 km²" },
              { value: 8, label: "8 km", hint: "64 km²" },
              { value: 10, label: "10 km", hint: "100 km²" },
            ]}
          />
          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <label htmlFor="date-field" className="text-xs font-medium uppercase tracking-wide text-ink-soft">Date</label>
              <Suspense fallback={<DateFieldFallback id="date-field" value={params.date} />}>
                <DateField id="date-field" value={params.date} onChange={(date) => update({ date })} />
              </Suspense>
            </div>
            <label className="flex flex-col gap-1.5">
              <span className="text-xs font-medium uppercase tracking-wide text-ink-soft">Time (local)</span>
              <select
                value={params.mode === "day" ? "day" : params.hour}
                onChange={(e) => (e.target.value === "day"
                  ? update({ mode: "day" })
                  : update({ mode: "hour", hour: e.target.value }))}
                className="h-10 rounded-full border border-line-strong bg-surface px-3 text-sm"
              >
                <option value="day">Full day (min · avg · max)</option>
                {HOURS.map((h) => <option key={h} value={h}>{h}</option>)}
              </select>
            </label>
          </div>
        </div>

        <ActionCard
          hasSelection={!!params.selection}
          dry={currentDry}
          job={currentJob}
          showing={showingCurrent}
          tilesError={tilesError}
          onGenerate={generate}
        />

        {heatmap && stats && (
          <>
            {overlay && (
              <div className="rounded-lg border border-wine-500 bg-surface p-4 shadow-[var(--shadow-card)]">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-medium uppercase tracking-wide text-ink-soft">Map is showing</p>
                    <p className="font-display text-base font-semibold text-wine-700">{overlay.title}</p>
                    <p className="text-sm text-ink-soft">{overlay.subtitle}</p>
                  </div>
                  <Provenance kind={overlay.provenance} />
                </div>
                {shownStats && (
                  <p className="mt-2 font-mono text-sm tabular-nums text-ink">
                    {shown!.format(shownStats.min)} – {shown!.format(shownStats.max)} · average {shown!.format(shownStats.mean)}
                  </p>
                )}
                {overlay.note && <p className="mt-1 text-xs text-ink-soft">{overlay.note}</p>}
                <Button variant="outline" size="sm" className="mt-3" onClick={() => setOverlay(null)}>
                  Back to temperature map
                </Button>
              </div>
            )}

            <div role="tablist" aria-label="Map analysis" className="grid grid-cols-5 gap-1 rounded-full border border-line bg-blush-50 p-1">
              {([["summary", "Summary"], ["hotspots", "Hotspots"], ["environment", "Conditions"], ["time", "Over time"], ["reports", "Reports"]] as const).map(([id, label]) => (
                <button key={id} role="tab" type="button" aria-selected={tab === id} onClick={() => setTab(id)}
                        className={`rounded-full px-1 py-1.5 text-xs font-medium transition-colors ${tab === id
                          ? "bg-surface text-wine-700 shadow-[var(--shadow-card)]" : "text-ink-soft hover:text-ink"}`}>
                  {label}
                </button>
              ))}
            </div>

            {!isHourly && (tab === "summary" || tab === "hotspots") && (
              <Segmented
                label="Metric"
                value={activeMetric.field}
                onChange={(f) => { setMetric(f); setSelectedSpot(null); }}
                options={metricOptions.map((m) => ({ value: m.field, label: m.label.replace("Daily ", "") }))}
              />
            )}

            <div role="tabpanel">
              {tab === "summary" && (
                <div className="flex flex-col gap-3">
                  <SummaryPanel heatmap={heatmap} title={loaded!.title} metricLabel={activeMetric.label}
                                stats={stats} unit={unit} />
                  {!!currentAnalysis?.data?.data_boundaries.length && (
                    <Callout tone="warning">
                      Data-quality note: this map contains a possible model boundary (a straight band of sudden change).
                      See the Hotspots tab.
                    </Callout>
                  )}
                </div>
              )}
              {tab === "hotspots" && (
                <HotspotsPanel
                  analysis={currentAnalysis?.data ?? null}
                  error={currentAnalysis?.error ?? null}
                  metricLabel={activeMetric.label}
                  formatValue={(v) => formatTemp(v, unit, 2)}
                  formatDiff={(v) => formatSignedDelta(v, unit)}
                  formatMagnitude={(v) => formatDelta(v, unit)}
                  selected={selectedSpot}
                  onSelect={(ref) => selectSpot(ref)}
                />
              )}
              {tab === "environment" && mapCentre && (
                <EnvironmentPanel
                  mapKey={heatmap.cache_key}
                  centre={mapCentre}
                  hotspots={currentAnalysis?.data?.hotspots.slice(0, 3) ?? []}
                  coolspots={currentAnalysis?.data?.coolspots.slice(0, 2) ?? []}
                  unit={unit}
                  onSpent={refreshCredits}
                />
              )}
              {tab === "time" && params.selection && (
                <OverTimePanel
                  base={{ latitude: params.selection.latitude, longitude: params.selection.longitude,
                          size_km: params.sizeKm, date: heatmap.date_time.start_date }}
                  baseKey={heatmap.cache_key}
                  unit={unit}
                  onShowLayer={(layer) => { setOverlay(layer); setSelectedSpot(null); }}
                  onSpent={refreshCredits}
                />
              )}
              {tab === "reports" && (
                <ReportsPanel
                  mapKey={heatmap.cache_key}
                  label={loaded!.title}
                  place={sel ? { latitude: sel.latitude, longitude: sel.longitude } : null}
                  sizeKm={params.sizeKm}
                  date={heatmap.date_time.start_date}
                  metric={activeMetric.field}
                  unit={unit}
                  onSpent={refreshCredits}
                />
              )}
            </div>
          </>
        )}

        <section aria-labelledby="showcase-title">
          <h2 id="showcase-title" className="text-xs font-medium uppercase tracking-wide text-ink-soft">
            Ready-made maps · free
          </h2>
          {bootError && <p className="mt-2 text-sm text-danger">{bootError}</p>}
          <ul className="mt-2 grid gap-2">
            {(showcase ?? []).filter((a) => a.cached).map((area) => (
              <li key={area.id}>
                <button
                  type="button"
                  onClick={() => openShowcase(area)}
                  className="flex w-full items-center justify-between rounded-lg border border-line bg-surface px-3.5 py-2.5 text-left shadow-[var(--shadow-card)] transition-colors hover:border-wine-500"
                >
                  <span>
                    <span className="block font-medium text-ink">{area.city}, {area.state}</span>
                    <span className="block text-xs text-ink-soft">
                      {formatDate(area.date)} · {area.size_km * area.size_km} km² · full day
                    </span>
                  </span>
                  <Badge tone="success">Saved</Badge>
                </button>
              </li>
            ))}
            {showcase === null && !bootError && <li className="text-sm text-ink-soft">Loading…</li>}
          </ul>
        </section>

        <footer className="mt-auto flex flex-col gap-1.5 border-t border-line pt-4 text-xs text-ink-soft">
          {credits?.credits_remaining != null && (
            <p className="flex items-center gap-1.5">
              <Coins aria-hidden className="size-3.5" />
              {credits.credits_remaining.toLocaleString()} FortyGuard credits left · today{" "}
              {credits.spent_today_estimated.toLocaleString()} / {credits.daily_cap.toLocaleString()}
            </p>
          )}
          <p>
            Temperature data: FortyGuard. Basemap: OpenFreeMap, © OpenMapTiles, © OpenStreetMap contributors.
            Place search: Nominatim (OpenStreetMap).
          </p>
          <p>
            Coverage is limited to supported US regions. <Link href="/status" className="underline">System status</Link>
          </p>
        </footer>
      </aside>
    </div>
  );
}

function ActionCard({ hasSelection, dry, job, showing, tilesError, onGenerate }: {
  hasSelection: boolean; dry: DryState | null; job: JobState | null; showing: boolean;
  tilesError: string | null; onGenerate: () => void;
}) {
  const box = "rounded-lg border p-4 text-sm";
  if (!hasSelection) {
    return (
      <div className={`${box} border-dashed border-line-strong text-ink-soft`}>
        Search for a place, use your location, or open a ready-made map below.
      </div>
    );
  }
  if (tilesError) return <Notice tone="danger" text={tilesError} />;
  if (job && ["submitting", "pending", "submitted", "processing"].includes(job.status)) {
    return (
      <div className={`${box} border-line bg-surface`} aria-live="polite">
        <p className="flex items-center gap-2 font-medium text-ink">
          <Loader2 aria-hidden className="size-4 animate-spin text-wine-700" /> Generating map…
        </p>
        <p className="mt-1 text-ink-soft">FortyGuard is processing this area ({job.status}). This usually takes 20–40 seconds.</p>
      </div>
    );
  }
  if (job?.status === "failed") return <Notice tone="danger" text={job.error ?? "The map could not be generated."} />;
  if (!dry) {
    return (
      <div className={`${box} border-line bg-surface text-ink-soft`} aria-live="polite">
        <Loader2 aria-hidden className="mr-2 inline size-4 animate-spin" /> Checking this area…
      </div>
    );
  }
  if (dry.error) return <Notice tone="danger" text={dry.error} />;
  const data = dry.data!;
  if (data.cached) {
    return (
      <div className={`${box} border-mint-100 bg-mint-50`} aria-live="polite">
        <p className="flex items-center gap-2 font-medium text-mint-700">
          <CircleCheck aria-hidden className="size-4" /> {showing ? "Showing saved map" : "Saved map found — loading"}
        </p>
        <p className="mt-1 text-ink-soft">{data.area_km2} km² at {data.granularity_m} m. Free to view.</p>
      </div>
    );
  }
  const budget = data.daily_budget;
  return (
    <div className={`${box} border-line bg-surface shadow-[var(--shadow-card)]`} aria-live="polite">
      <p className="font-medium text-ink">New map for this area</p>
      <p className="mt-1 text-ink-soft">
        {data.area_km2} km² at {data.granularity_m} m. Uses <strong className="text-ink">{data.estimated_credits.toLocaleString()}</strong>{" "}
        FortyGuard credits (today: {budget.spent_today_estimated.toLocaleString()} of {budget.daily_cap.toLocaleString()}).
      </p>
      {budget.within_cap ? (
        <Button className="mt-3 w-full" onClick={onGenerate}>Generate map</Button>
      ) : (
        <Notice tone="warning" text="Today's credit limit has been reached. Saved maps remain free to view." />
      )}
      <p className="mt-2 text-xs text-ink-soft">Some US locations are outside FortyGuard coverage; those requests are refused free of charge.</p>
    </div>
  );
}

function Notice({ tone, text }: { tone: "danger" | "warning"; text: string }) {
  const styles = tone === "danger" ? "border-blush-200 bg-blush-100 text-wine-900" : "border-transparent bg-warning-bg text-warning-ink";
  return (
    <div role="alert" className={`mt-0 flex gap-2 rounded-lg border p-4 text-sm ${styles}`}>
      <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
      <span>{text}</span>
    </div>
  );
}
