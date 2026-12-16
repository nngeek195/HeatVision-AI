import { Badge } from "@/components/ui/badge";
import type { CompactHeatmap } from "@/lib/api";
import { formatDate, formatDelta, formatTempBoth, type TempUnit } from "@/lib/units";

type Stats = { min: number; max: number; mean: number; sd: number; n: number };

export function describeTime(heatmap: CompactHeatmap): string {
  const dt = heatmap.date_time;
  const day = formatDate(dt.start_date);
  return dt.filter_type === 1 ? `${day}, ${dt.start_time} local time` : `${day}, full day`;
}

/** Measured statistics for the selected metric of the loaded map. */
export function SummaryPanel({ heatmap, title, metricLabel, stats, unit }: {
  heatmap: CompactHeatmap; title: string; metricLabel: string; stats: Stats; unit: TempUnit;
}) {
  const areaKm2 = heatmap.n_tiles * (heatmap.granularity_m / 1000) ** 2;
  const rows: [string, string][] = [
    ["Coolest tile", formatTempBoth(stats.min, unit)],
    ["Average", formatTempBoth(stats.mean, unit)],
    ["Warmest tile", formatTempBoth(stats.max, unit)],
    ["Spread (warmest − coolest)", formatDelta(stats.max - stats.min, unit)],
    ["Variation (std. dev.)", formatDelta(stats.sd, unit)],
  ];
  return (
    <section aria-labelledby="summary-title" className="rounded-lg border border-line bg-surface p-4 shadow-[var(--shadow-card)]">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 id="summary-title" className="truncate font-display text-lg font-semibold text-wine-700">{title}</h2>
          <p className="text-sm text-ink-soft">{describeTime(heatmap)}</p>
        </div>
        <Badge tone="success">Measured</Badge>
      </div>
      <h3 className="mt-4 text-xs font-medium uppercase tracking-wide text-ink-soft">{metricLabel}</h3>
      <dl className="mt-2 divide-y divide-line">
        {rows.map(([k, v]) => (
          <div key={k} className="flex items-baseline justify-between gap-3 py-1.5 text-sm">
            <dt className="text-ink-soft">{k}</dt>
            <dd className="text-right font-mono tabular-nums text-ink">{v}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-3 text-xs leading-5 text-ink-soft">
        {stats.n.toLocaleString()} tiles of {heatmap.granularity_m} m covering ≈{areaKm2.toFixed(0)} km².
        Source: FortyGuard Temperature API. Values are FortyGuard&apos;s tile temperatures, rounded to 0.01 °C.
      </p>
    </section>
  );
}
