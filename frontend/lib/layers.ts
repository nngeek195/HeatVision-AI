import type { MapData } from "@/components/heat-map";
import type { ProvenanceKind } from "@/components/provenance";
import type { CompactHeatmap, Comparison, DateTimeSpec } from "@/lib/api";
import { formatDate } from "@/lib/units";

/** An alternative map layer shown instead of the base temperature map (period analysis, difference). */
export type Layer = {
  key: string;
  title: string;
  subtitle: string;
  kind: "temperature" | "hours" | "hour_of_day" | "difference";
  data: MapData;
  field: string;
  fieldLabel: string;
  scale: "sequential" | "diverging";
  provenance: ProvenanceKind;
  note?: string;
};

export function describePeriod(dt: DateTimeSpec): string {
  if (dt.filter_type === 4) return `${formatDate(dt.start_date)} – ${formatDate(dt.end_date)}`;
  if (dt.filter_type === 1) return `${formatDate(dt.start_date)}, ${dt.start_time} local`;
  return `${formatDate(dt.start_date)}, full day`;
}

/** Build a layer from a stored FortyGuard heatmap (analysis types carry a single `value`). */
export function layerFromCompact(c: CompactHeatmap, threshold?: number | null, direction?: string | null): Layer {
  const base = { key: c.cache_key, subtitle: describePeriod(c.date_time), provenance: "measured" as const,
                 data: { tiles: c.tiles, fields: c.fields, bounds: c.bounds }, scale: "sequential" as const };
  const t = threshold != null ? `${threshold} °C` : "the threshold";
  const dir = direction === "below" ? "below" : "above";
  switch (c.analytic_type) {
    case "exceedance":
      return { ...base, kind: "hours", field: "value", title: `Hours ${dir} ${t}`, fieldLabel: `Hours ${dir} ${t}`,
               note: "Count of hours each tile spent past the threshold in the period (not degree-hours)." };
    case "persistence":
      return { ...base, kind: "hours", field: "value", title: `Longest run ${dir} ${t}`,
               fieldLabel: `Longest continuous run ${dir} ${t}`,
               note: "Longest unbroken stretch of hours past the threshold within the period." };
    case "time_of_measure":
      return { ...base, kind: "hour_of_day", field: "value", title: "Hour of daily peak", fieldLabel: "Hour of peak (UTC)",
               note: "FortyGuard reports this hour in UTC at 60–100 m resolution." };
    default:
      return { ...base, kind: "temperature", field: "average_temperature", title: "Average temperature over the period",
               fieldLabel: "Period average" };
  }
}

export function layerFromComparison(cmp: Comparison): Layer {
  const tiles = cmp.difference_tiles;
  const xs = tiles.flatMap((t) => [t[0], t[2]]);
  const ys = tiles.flatMap((t) => [t[1], t[3]]);
  return {
    key: `${cmp.a.cache_key}:${cmp.b.cache_key}:${cmp.field}`,
    title: "Temperature change",
    subtitle: `${describePeriod(cmp.a.date_time)} → ${describePeriod(cmp.b.date_time)}`,
    kind: "difference", field: "difference", fieldLabel: "Change (later − earlier)", scale: "diverging",
    provenance: "derived",
    data: { tiles, fields: ["difference"], bounds: [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)] },
    note: "Per-tile difference between two measured maps of the same area.",
  };
}
