"use client";

import { useId } from "react";

import { cn } from "@/lib/cn";

/** Accessible single-choice control (native radio group styled as a segmented button). */
export function Segmented<T extends string | number>({
  label, value, options, onChange, className,
}: {
  label: string;
  value: T;
  options: { value: T; label: string; hint?: string }[];
  onChange: (value: T) => void;
  className?: string;
}) {
  const name = useId();
  return (
    <fieldset className={cn("min-w-0", className)}>
      <legend className="mb-1.5 text-xs font-medium uppercase tracking-wide text-ink-soft">{label}</legend>
      <div className="flex rounded-full border border-line bg-blush-50 p-1">
        {options.map((opt) => {
          const checked = opt.value === value;
          return (
            <label
              key={String(opt.value)}
              title={opt.hint}
              className={cn(
                "flex-1 cursor-pointer rounded-full px-3 py-1.5 text-center text-sm transition-colors",
                "has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-1 has-[:focus-visible]:outline-wine-500",
                checked ? "bg-surface font-medium text-wine-700 shadow-[var(--shadow-card)]" : "text-ink-soft hover:text-ink",
              )}
            >
              <input
                type="radio"
                name={name}
                className="sr-only"
                checked={checked}
                onChange={() => onChange(opt.value)}
              />
              {opt.label}
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}
