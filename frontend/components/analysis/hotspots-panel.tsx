"use client";

import { Info, TriangleAlert } from "lucide-react";

import { Provenance } from "@/components/provenance";
import type { Analysis, Spot } from "@/lib/api";
import { cn } from "@/lib/cn";
import type { SpotRef } from "@/components/heat-map";

/** Ranked hot and cool spots for the current map metric, plus data-quality warnings. */
export function HotspotsPanel({ analysis, error, metricLabel, formatValue, formatDiff, formatMagnitude, selected, onSelect }: {
  analysis: Analysis | null; error: string | null; metricLabel: string;
  formatValue: (v: number) => string; formatDiff: (v: number) => string; formatMagnitude: (v: number) => string;
  selected: SpotRef | null; onSelect: (ref: SpotRef, spot: Spot) => void;
}) {
  if (error) return <p className="text-sm text-danger">{error}</p>;
  if (!analysis) return <p className="text-sm text-ink-soft">Analysing tiles…</p>;
  const m = analysis.method;
  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm text-ink-soft">
          Clusters of tiles in the warmest {100 - m.hot_percentile}% (≥ {formatValue(m.hot_threshold)}) and coolest{" "}
          {m.cool_percentile}% (≤ {formatValue(m.cool_threshold)}) of this map&apos;s {metricLabel.toLowerCase()}, ranked by
          size × difference from the area average ({formatValue(analysis.area_mean)}).
        </p>
        <Provenance kind="derived" />
      </div>

      {analysis.low_contrast && (
        <Callout tone="warning">
          Temperatures in this area are very uniform: every spot is within {formatMagnitude(m.weak_spot_threshold)} of the
          average. The spots below are statistical ranks, not meaningful hot or cool areas.
        </Callout>
      )}
      {analysis.data_boundaries.map((b, i) => (
        <Callout key={i} tone="warning">
          Possible data boundary: a straight {b.orientation} band ({b.width_tiles} tile{b.width_tiles > 1 ? "s" : ""}, dashed
          line on the map) across which values {b.total_step < 0 ? "drop" : "rise"} by {formatMagnitude(Math.abs(b.total_step))}{" "}
          going {b.orientation === "east-west" ? "north" : "east"}. {Math.round(b.min_consistency * 100)}% of{" "}
          {b.pairs_per_line} neighbouring tile pairs on each line jump the same way, versus a typical neighbour difference
          of {formatMagnitude(b.typical_neighbour_difference)}. This pattern usually comes from the underlying model grid
          rather than the city, so treat differences across it with caution.
        </Callout>
      ))}

      <SpotList title="Hot spots" kind="hot" spots={analysis.hotspots} {...{ formatValue, formatDiff, selected, onSelect }} />
      <SpotList title="Cool spots" kind="cool" spots={analysis.coolspots} {...{ formatValue, formatDiff, selected, onSelect }} />
      <p className="flex gap-1.5 text-xs text-ink-soft">
        <Info aria-hidden className="mt-0.5 size-3.5 shrink-0" />
        Minimum cluster size {m.min_cluster_tiles} tiles; neighbours share an edge. Click a spot to outline it on the map.
      </p>
    </div>
  );
}

function SpotList({ title, kind, spots, formatValue, formatDiff, selected, onSelect }: {
  title: string; kind: "hot" | "cool"; spots: Spot[];
  formatValue: (v: number) => string; formatDiff: (v: number) => string;
  selected: SpotRef | null; onSelect: (ref: SpotRef, spot: Spot) => void;
}) {
  return (
    <section>
      <h3 className="text-xs font-medium uppercase tracking-wide text-ink-soft">{title}</h3>
      {spots.length === 0 && <p className="mt-1 text-sm text-ink-soft">None large enough to report.</p>}
      <ol className="mt-1.5 flex flex-col gap-1.5">
        {spots.map((s) => {
          const active = selected?.kind === kind && selected.rank === s.rank;
          return (
            <li key={s.rank}>
              <button
                type="button"
                onClick={() => onSelect({ kind, rank: s.rank }, s)}
                aria-pressed={active}
                className={cn(
                  "flex w-full items-center gap-3 rounded-lg border px-3 py-2 text-left text-sm transition-colors",
                  active ? "border-wine-500 bg-blush-100" : "border-line bg-surface hover:border-wine-500",
                )}
              >
                <span className={cn("flex size-7 shrink-0 items-center justify-center rounded-full text-xs font-semibold text-white",
                  kind === "hot" ? "bg-wine-700" : "bg-slate-700")}>
                  {kind === "hot" ? "H" : "C"}{s.rank}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block font-mono tabular-nums text-ink">
                    {formatValue(s.mean)} <span className="text-ink-soft">({formatDiff(s.difference_from_area_mean)})</span>
                  </span>
                  <span className="block text-xs text-ink-soft">
                    {s.area_km2.toFixed(2)} km² · {s.n_tiles} tiles{s.weak ? " · weak" : ""}
                  </span>
                </span>
                {s.touches_data_boundary && (
                  <TriangleAlert aria-label="Touches a possible data boundary" className="size-4 shrink-0 text-warning-ink" />
                )}
              </button>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

export function Callout({ tone, children }: { tone: "warning" | "info"; children: React.ReactNode }) {
  return (
    <div role="note" className={cn("flex gap-2 rounded-lg p-3 text-sm",
      tone === "warning" ? "bg-warning-bg text-warning-ink" : "bg-mint-50 text-ink")}>
      {tone === "warning" ? <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
        : <Info aria-hidden className="mt-0.5 size-4 shrink-0" />}
      <span>{children}</span>
    </div>
  );
}
