"use client";

const EARLIEST_DATE = "2021-01-01"; // FortyGuard catalogue start (quickstart README)

function todayIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

const inputClass = "h-10 w-full rounded-full border border-line-strong bg-surface px-3 text-sm";

/**
 * Date picker limited to 2021-01-01 … today. Reads the current date during render,
 * so it must sit inside a <Suspense> boundary (Next.js Cache Components).
 */
export function DateField({ value, onChange, id }: { value: string; onChange: (v: string) => void; id: string }) {
  return (
    <input
      id={id}
      type="date"
      value={value}
      min={EARLIEST_DATE}
      max={todayIso()}
      onChange={(e) => e.target.value && onChange(e.target.value)}
      className={inputClass}
    />
  );
}

export function DateFieldFallback({ value, id }: { value: string; id: string }) {
  return <input id={id} type="date" value={value} disabled readOnly className={inputClass} />;
}
