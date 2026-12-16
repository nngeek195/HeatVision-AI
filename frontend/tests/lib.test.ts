import { describe, expect, it } from "vitest";

import { columnStats, inUnitedStates, tilesToGeoJSON } from "@/lib/geo";
import { colorFor, HEAT_RAMP, normalise, rampExpression } from "@/lib/heat-scale";
import { cToF, formatDate, formatDelta, formatTemp, formatTempBoth } from "@/lib/units";

const luminance = (hex: string) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};

describe("heat scale", () => {
  it("ramp gets strictly darker (sequential, light → dark)", () => {
    const lum = HEAT_RAMP.map(luminance);
    lum.slice(1).forEach((l, i) => expect(l).toBeLessThan(lum[i]));
  });

  it("maps the range ends to the ramp ends and clamps outside values", () => {
    expect(colorFor(30, 30, 40)).toBe(HEAT_RAMP[0]);
    expect(colorFor(40, 30, 40)).toBe(HEAT_RAMP[HEAT_RAMP.length - 1]);
    expect(colorFor(25, 30, 40)).toBe(HEAT_RAMP[0]);
    expect(colorFor(99, 30, 40)).toBe(HEAT_RAMP[HEAT_RAMP.length - 1]);
  });

  it("is monotonic: warmer values are never lighter", () => {
    const lums = [30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40].map((v) => luminance(colorFor(v, 30, 40)));
    lums.slice(1).forEach((l, i) => expect(l).toBeLessThanOrEqual(lums[i] + 1e-9));
  });

  it("handles a perfectly flat map without dividing by zero", () => {
    expect(normalise(37, 37, 37)).toBe(0.5);
    expect(colorFor(37, 37, 37)).toMatch(/^#[0-9a-f]{6}$/);
    const expr = rampExpression("v", 37, 37) as (string | number)[];
    const stops = expr.slice(3).filter((x) => typeof x === "number") as number[];
    stops.slice(1).forEach((s, i) => expect(s).toBeGreaterThan(stops[i])); // strictly increasing
  });

  it("builds a MapLibre interpolate expression with one stop per ramp colour", () => {
    const expr = rampExpression("average_temperature", 30, 40);
    expect(expr.slice(0, 3)).toEqual(["interpolate", ["linear"], ["get", "average_temperature"]]);
    expect(expr.length).toBe(3 + HEAT_RAMP.length * 2);
  });
});

describe("units", () => {
  it("converts and formats", () => {
    expect(cToF(100)).toBe(212);
    expect(formatTemp(40.207, "C")).toBe("40.2 °C");
    expect(formatTemp(40.207, "F")).toBe("104.4 °F");
    expect(formatTempBoth(40.207, "F")).toBe("104.4 °F (40.2 °C)");
    expect(formatTemp(null, "F")).toBe("—");
  });

  it("formats differences without the +32 offset", () => {
    expect(formatDelta(1, "F")).toBe("1.80 °F");
    expect(formatDelta(0.12, "C")).toBe("0.12 °C");
  });

  it("formats ISO dates without timezone drift", () => {
    expect(formatDate("2025-07-15")).toBe("Jul 15, 2025");
  });
});

describe("geo", () => {
  it("recognises US locations", () => {
    expect(inUnitedStates(33.4484, -112.074)).toBe(true); // Phoenix
    expect(inUnitedStates(61.2, -149.9)).toBe(true); // Anchorage
    expect(inUnitedStates(21.3, -157.86)).toBe(true); // Honolulu
    expect(inUnitedStates(51.5, -0.12)).toBe(false); // London
  });

  it("converts compact tiles to GeoJSON polygons with named values", () => {
    const fc = tilesToGeoJSON([[0, 0, 1, 1, 30.5, 28, 33]], ["average_temperature", "min_temperature", "max_temperature"]);
    expect(fc.features[0].properties).toEqual({ average_temperature: 30.5, min_temperature: 28, max_temperature: 33 });
    expect(fc.features[0].geometry.coordinates[0]).toEqual([[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]);
    expect(fc.features[0].id).toBe(0);
  });

  it("computes column statistics, ignoring missing values", () => {
    const s = columnStats([[0, 0, 1, 1, 30], [0, 0, 1, 1, 32], [0, 0, 1, 1, null as unknown as number]], 0)!;
    expect(s).toMatchObject({ min: 30, max: 32, mean: 31, sd: 1, n: 2 });
    expect(columnStats([], 0)).toBeNull();
  });
});
