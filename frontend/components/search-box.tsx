"use client";

import { LocateFixed, MapPin, Search } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { api, ApiError, type Place } from "@/lib/api";
import { cn } from "@/lib/cn";
import { inUnitedStates } from "@/lib/geo";

export type Selection = { latitude: number; longitude: number; label: string };

/** Place search (ARIA combobox) plus a "use my location" button. */
export function SearchBox({ onSelect }: { onSelect: (s: Selection) => void }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Place[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [locating, setLocating] = useState(false);
  const listId = useId();
  const skipNext = useRef(false);
  const visible = open && query.trim().length >= 3 && results.length > 0;

  useEffect(() => {
    if (skipNext.current) {
      skipNext.current = false;
      return;
    }
    const q = query.trim();
    if (q.length < 3) return; // short queries show nothing (see `visible` below)
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setBusy(true);
      setMessage(null);
      api.geocode(q, controller.signal)
        .then(({ results }) => {
          setResults(results);
          setActive(results.length ? 0 : -1);
          setOpen(true);
          if (!results.length) setMessage("No US places found for that search.");
        })
        .catch((err) => {
          if (!controller.signal.aborted) setMessage(err instanceof ApiError ? err.message : "Search failed.");
        })
        .finally(() => {
          if (!controller.signal.aborted) setBusy(false);
        });
    }, 450);
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [query]);

  function choose(place: Place) {
    skipNext.current = true;
    setQuery(place.display_name);
    setOpen(false);
    onSelect({ latitude: place.latitude, longitude: place.longitude, label: place.display_name });
  }

  function onKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (!visible) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((i) => (i + 1) % results.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((i) => (i - 1 + results.length) % results.length);
    } else if (e.key === "Enter" && active >= 0) {
      e.preventDefault();
      choose(results[active]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  }

  function locate() {
    if (!("geolocation" in navigator)) {
      setMessage("Your browser does not support location.");
      return;
    }
    setLocating(true);
    setMessage(null);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false);
        const { latitude, longitude } = pos.coords;
        if (!inUnitedStates(latitude, longitude)) {
          setMessage("Your location appears to be outside the United States. FortyGuard data covers US locations only.");
          return;
        }
        onSelect({ latitude, longitude, label: "Your location" });
      },
      (err) => {
        setLocating(false);
        setMessage(err.code === err.PERMISSION_DENIED
          ? "Location permission was denied. You can search for a place instead."
          : "Could not determine your location.");
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 600000 },
    );
  }

  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={`${listId}-input`} className="text-xs font-medium uppercase tracking-wide text-ink-soft">
        Find a US place
      </label>
      <div className="flex gap-2">
        <div className="relative flex-1">
          <Search aria-hidden className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink-soft" />
          <input
            id={`${listId}-input`}
            role="combobox"
            aria-expanded={visible}
            aria-controls={listId}
            aria-autocomplete="list"
            aria-activedescendant={visible && active >= 0 ? `${listId}-opt-${active}` : undefined}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={onKeyDown}
            onFocus={() => results.length && setOpen(true)}
            onBlur={() => setTimeout(() => setOpen(false), 150)}
            placeholder="City, neighbourhood or address"
            className="h-10 w-full rounded-full border border-line-strong bg-surface pl-9 pr-3 text-sm placeholder:text-ink-soft focus-visible:outline-2 focus-visible:outline-wine-500"
          />
          {visible && (
            <ul
              id={listId}
              role="listbox"
              className="absolute z-20 mt-1.5 max-h-72 w-full overflow-auto rounded-lg border border-line bg-surface p-1 shadow-[var(--shadow-float)]"
            >
              {results.map((place, i) => (
                <li
                  key={`${place.latitude},${place.longitude},${i}`}
                  id={`${listId}-opt-${i}`}
                  role="option"
                  aria-selected={i === active}
                  onMouseDown={(e) => {
                    e.preventDefault();
                    choose(place);
                  }}
                  onMouseEnter={() => setActive(i)}
                  className={cn(
                    "flex cursor-pointer items-start gap-2 rounded-md px-2.5 py-2 text-sm",
                    i === active ? "bg-blush-100" : "",
                  )}
                >
                  <MapPin aria-hidden className="mt-0.5 size-4 shrink-0 text-wine-700" />
                  <span>
                    <span className="block font-medium text-ink">{place.name}</span>
                    <span className="block text-xs text-ink-soft">{place.display_name}</span>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <Button variant="outline" size="icon" onClick={locate} disabled={locating}
                aria-label="Use my location" title="Use my location">
          <LocateFixed aria-hidden className={cn("size-4", locating && "animate-pulse")} />
        </Button>
      </div>
      <p className="min-h-4 text-xs text-ink-soft" aria-live="polite">
        {busy ? "Searching…" : locating ? "Finding your location…" : message}
      </p>
    </div>
  );
}
