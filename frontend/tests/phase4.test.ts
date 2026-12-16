import { describe, expect, it } from "vitest";

import type { CompactHeatmap, Comparison } from "@/lib/api";
import { DIVERGING_RAMP, divergingExpression } from "@/lib/heat-scale";
import { describePeriod, layerFromComparison, layerFromCompact } from "@/lib/layers";
import { formatHours, formatSignedDelta, formatUtcHour, toCelsius } from "@/lib/units";

const lum = (hex: string) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};

describe("diverging scale", () => {
  it("has a neutral grey midpoint and arms that darken away from it", () => {
    const mid = (DIVERGING_RAMP.length - 1) / 2;
    expect(DIVERGING_RAMP[mid]).toBe("#efefef");
    for (let i = 0; i < mid; i++) {
      expect(lum(DIVERGING_RAMP[i])).toBeLessThan(lum(DIVERGING_RAMP[i + 1])); // blue arm lightens to mid
      expect(lum(DIVERGING_RAMP[DIVERGING_RAMP.length - 1 - i])).toBeLessThan(lum(DIVERGING_RAMP[DIVERGING_RAMP.length - 2 - i]));
    }
  });

  it("is symmetric around zero", () => {
    const stops = divergingExpression("d", 2).slice(3).filter((x) => typeof x === "number") as number[];
    expect(stops[0]).toBe(-2);
    expect(stops[stops.length - 1]).toBe(2);
    expect(stops[(stops.length - 1) / 2]).toBeCloseTo(0);
  });
});

describe("formatters", () => {
  it("formats signed changes, hours and UTC hours", () => {
    expect(formatSignedDelta(1, "C")).toBe("+1.00 °C");
    expect(formatSignedDelta(-0.5, "F")).toBe("-0.90 °F");
    expect(formatSignedDelta(null, "C")).toBe("—");
    expect(formatHours(138)).toBe("138 h");
    expect(formatHours(10.96)).toBe("11.0 h");
    expect(formatUtcHour(22)).toBe("22:00 UTC");
    expect(formatUtcHour(24)).toBe("00:00 UTC");
  });

  it("converts thresholds from the display unit to °C", () => {
    expect(toCelsius(104, "F")).toBeCloseTo(40);
    expect(toCelsius(40, "C")).toBe(40);
  });
});

const base: Omit<CompactHeatmap, "analytic_type" | "fields" | "tiles"> = {
  cache_key: "k", activity_id: null, stored_at: null, granularity_m: 100,
  date_time: { start_date: "2025-07-01", end_date: "2025-07-31", filter_type: 4 },
  aoi: { type: "FeatureCollection", features: [] }, units: "hour", n_tiles: 1,
  bounds: [0, 0, 1, 1], stats: {}, source: "FortyGuard Temperature API",
};

describe("layers", () => {
  it("describes periods", () => {
    expect(describePeriod({ start_date: "2025-07-01", end_date: "2025-07-31", filter_type: 4 })).toBe("Jul 1, 2025 – Jul 31, 2025");
    expect(describePeriod({ start_date: "2025-07-15", filter_type: 1, start_time: "15:00" })).toBe("Jul 15, 2025, 15:00 local");
  });

  it("builds hour layers for exceedance and persistence", () => {
    const ex = layerFromCompact({ ...base, analytic_type: "exceedance", fields: ["value"], tiles: [[0, 0, 1, 1, 138]] }, 40, "above");
    expect(ex).toMatchObject({ kind: "hours", field: "value", title: "Hours above 40 °C", provenance: "measured" });
    const pe = layerFromCompact({ ...base, analytic_type: "persistence", fields: ["value"], tiles: [] }, 40, "below");
    expect(pe.title).toBe("Longest run below 40 °C");
    const tm = layerFromCompact({ ...base, analytic_type: "time_of_measure", fields: ["value"], tiles: [] });
    expect(tm.kind).toBe("hour_of_day");
  });

  it("builds a derived, diverging difference layer from a comparison", () => {
    const cmp = {
      provenance: "derived", field: "average_temperature",
      a: { cache_key: "a", date_time: { start_date: "2024-07-15", filter_type: 3 }, min: 0, mean: 0, max: 0, n_tiles: 1 },
      b: { cache_key: "b", date_time: { start_date: "2025-07-15", filter_type: 3 }, min: 0, mean: 0, max: 0, n_tiles: 1 },
      change: { min: 0, mean: 0, max: 0 }, matched_tiles: 2, difference_stats: null,
      difference_tiles: [[0, 0, 1, 1, 0.5], [1, 0, 2, 1, -0.2]],
    } as Comparison;
    const layer = layerFromComparison(cmp);
    expect(layer).toMatchObject({ kind: "difference", scale: "diverging", provenance: "derived", field: "difference" });
    expect(layer.data.bounds).toEqual([0, 0, 2, 1]);
    expect(layer.subtitle).toBe("Jul 15, 2024, full day → Jul 15, 2025, full day");
  });
});
