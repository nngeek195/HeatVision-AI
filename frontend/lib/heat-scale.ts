/**
 * Sequential heat scale: one hue (orange, OKLCH h≈48), light → dark.
 * Generated and checked with the dataviz validator (lightness strictly decreasing,
 * single hue, adjacent ΔL ≥ 0.06). Step 100 (#fee5d9) is omitted so the coolest
 * tiles stay visible over the light basemap. Brand colours are never used here.
 */
export const HEAT_RAMP = ["#febd9b", "#ff8f52", "#ea6a04", "#c15602", "#9a4300", "#6d3717"] as const;

/** Position (0..1) of a value within [min, max]; a flat map maps to the middle. */
export function normalise(value: number, min: number, max: number): number {
  if (!Number.isFinite(value)) return NaN;
  if (max <= min) return 0.5;
  return Math.min(1, Math.max(0, (value - min) / (max - min)));
}

function hexToRgb(hex: string): [number, number, number] {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

/** Colour for a value: linear interpolation between neighbouring ramp stops. */
export function colorFor(value: number, min: number, max: number): string {
  const t = normalise(value, min, max);
  if (Number.isNaN(t)) return "#cccccc";
  const scaled = t * (HEAT_RAMP.length - 1);
  const i = Math.min(HEAT_RAMP.length - 2, Math.floor(scaled));
  const f = scaled - i;
  const [a, b] = [hexToRgb(HEAT_RAMP[i]), hexToRgb(HEAT_RAMP[i + 1])];
  const mix = a.map((c, k) => Math.round(c + (b[k] - c) * f));
  return `#${mix.map((c) => c.toString(16).padStart(2, "0")).join("")}`;
}

/** MapLibre `interpolate` expression spreading the ramp evenly over [min, max]. */
export function rampExpression(property: string, min: number, max: number): unknown[] {
  const hi = max > min ? max : min + 0.01;
  const stops = HEAT_RAMP.flatMap((color, i) => [min + ((hi - min) * i) / (HEAT_RAMP.length - 1), color]);
  return ["interpolate", ["linear"], ["get", property], ...stops];
}

/**
 * Diverging scale for changes (B − A): blue = cooler, red = warmer, neutral grey = no change.
 * Blue arm = dataviz reference blue steps 600/400/200; red arm generated at matching OKLCH
 * lightness (hue ≈ 25°) so equal magnitudes look equally strong. Checked: arms symmetric
 * in lightness, each arm monotonic towards the neutral midpoint #efefef.
 */
export const DIVERGING_RAMP = ["#1757ac", "#338ced", "#9dc8f7", "#efefef", "#f4b0a9", "#de5955", "#9d2b2b"] as const;

/** Symmetric MapLibre expression: −limit → blue end, 0 → neutral, +limit → red end. */
export function divergingExpression(property: string, limit: number): unknown[] {
  const l = limit > 0 ? limit : 0.01;
  const n = DIVERGING_RAMP.length - 1;
  const stops = DIVERGING_RAMP.flatMap((color, i) => [-l + (2 * l * i) / n, color]);
  return ["interpolate", ["linear"], ["get", property], ...stops];
}
