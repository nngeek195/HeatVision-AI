import { DIVERGING_RAMP, HEAT_RAMP } from "@/lib/heat-scale";

/**
 * Colour legend for the current layer. Always states the real range so small spreads
 * aren't over-read. Diverging layers are symmetric around zero.
 */
export function Legend({ label, min, max, scale, format, spread, note }: {
  label: string; min: number; max: number; scale: "sequential" | "diverging";
  format: (v: number) => string; spread?: string; note?: string;
}) {
  const ramp = scale === "diverging" ? DIVERGING_RAMP : HEAT_RAMP;
  const gradient = `linear-gradient(to right, ${ramp.join(", ")})`;
  const limit = Math.max(Math.abs(min), Math.abs(max));
  return (
    <div className="w-[min(20rem,calc(100vw-2rem))] rounded-lg border border-line bg-surface/95 p-3 shadow-[var(--shadow-float)] backdrop-blur">
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-xs font-medium text-ink">{label}</span>
        {spread && <span className="text-[11px] text-ink-soft">{spread}</span>}
      </div>
      <div className="mt-2 h-2.5 rounded-full" style={{ background: gradient }} aria-hidden />
      <div className="mt-1 flex justify-between font-mono text-xs tabular-nums text-ink">
        {scale === "diverging" ? (
          <>
            <span>{format(-limit)}</span>
            <span>0</span>
            <span>{format(limit)}</span>
          </>
        ) : (
          <>
            <span>{format(min)}</span>
            <span>{format(max)}</span>
          </>
        )}
      </div>
      <p className="mt-1.5 text-[11px] leading-4 text-ink-soft">
        {note ?? (scale === "diverging"
          ? "Blue = cooler, red = warmer, grey = no change."
          : "Colours are stretched to this map's own range. Darker = higher.")}
      </p>
    </div>
  );
}
