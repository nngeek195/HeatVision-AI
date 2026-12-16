export type TempUnit = "F" | "C";

export const cToF = (c: number) => (c * 9) / 5 + 32;

/** Format a Celsius value in the chosen unit, e.g. "98.6 °F". */
export function formatTemp(celsius: number | null | undefined, unit: TempUnit, digits = 1): string {
  if (celsius == null || !Number.isFinite(celsius)) return "—";
  const v = unit === "F" ? cToF(celsius) : celsius;
  return `${v.toFixed(digits)} °${unit}`;
}

/** Format a temperature *difference* (no +32 offset for °F). */
export function formatDelta(celsiusDelta: number, unit: TempUnit, digits = 2): string {
  const v = unit === "F" ? (celsiusDelta * 9) / 5 : celsiusDelta;
  return `${v.toFixed(digits)} °${unit}`;
}

/** Primary unit with the other in brackets, e.g. "104.3 °F (40.2 °C)". */
export function formatTempBoth(celsius: number | null | undefined, unit: TempUnit): string {
  if (celsius == null || !Number.isFinite(celsius)) return "—";
  const other: TempUnit = unit === "F" ? "C" : "F";
  return `${formatTemp(celsius, unit)} (${formatTemp(celsius, other)})`;
}

export function formatDate(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString("en-US", {
    year: "numeric", month: "short", day: "numeric", timeZone: "UTC",
  });
}

/** Signed temperature change, e.g. "+1.80 °F". */
export function formatSignedDelta(celsiusDelta: number | null | undefined, unit: TempUnit, digits = 2): string {
  if (celsiusDelta == null || !Number.isFinite(celsiusDelta)) return "—";
  const s = formatDelta(celsiusDelta, unit, digits);
  return celsiusDelta > 0 ? `+${s}` : s;
}

export const formatHours = (h: number | null | undefined) =>
  h == null || !Number.isFinite(h) ? "—" : `${h.toFixed(h % 1 === 0 ? 0 : 1)} h`;

export const formatUtcHour = (h: number | null | undefined) =>
  h == null || !Number.isFinite(h) ? "—" : `${String(Math.round(h) % 24).padStart(2, "0")}:00 UTC`;

/** Convert a temperature entered in the display unit to °C. */
export const toCelsius = (value: number, unit: TempUnit) => (unit === "F" ? ((value - 32) * 5) / 9 : value);
