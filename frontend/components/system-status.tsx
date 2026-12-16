"use client";

import { useCallback, useEffect, useState } from "react";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8010";

type Check = {
  ok: boolean;
  missing?: string[];
  missing_tables?: string[];
  latency_ms?: number;
  error?: string;
  detail?: string;
};

type Readiness = {
  status: "ready" | "not_ready";
  checks: { config: Check; database: Check };
};

type State =
  | { kind: "loading" }
  | { kind: "unreachable"; message: string }
  | { kind: "loaded"; data: Readiness };

export function SystemStatus() {
  const [state, setState] = useState<State>({ kind: "loading" });

  const load = useCallback(async () => {
    setState({ kind: "loading" });
    try {
      // 503 still carries a JSON body describing which check failed.
      const resp = await fetch(`${API_BASE_URL}/health/ready`, { cache: "no-store" });
      const data = (await resp.json()) as Readiness;
      setState({ kind: "loaded", data });
    } catch {
      setState({
        kind: "unreachable",
        message: `Could not reach the backend at ${API_BASE_URL}. Is it running?`,
      });
    }
  }, []);

  useEffect(() => {
    // Fetch once on mount; the state update happens after the request resolves.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    load();
  }, [load]);

  return (
    <section
      aria-labelledby="status-heading"
      className="rounded-2xl border border-line bg-surface p-6 shadow-sm"
    >
      <div className="flex items-center justify-between gap-4">
        <h2 id="status-heading" className="text-lg font-semibold text-ink">
          System status
        </h2>
        <button
          type="button"
          onClick={load}
          className="rounded-full bg-slate-700 px-4 py-1.5 text-sm font-medium text-mint-100 transition hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-wine-500"
        >
          Re-check
        </button>
      </div>

      <div className="mt-5" aria-live="polite">
        {state.kind === "loading" && <p className="text-ink-soft">Checking…</p>}

        {state.kind === "unreachable" && (
          <StatusRow label="Backend API" ok={false} detail={state.message} />
        )}

        {state.kind === "loaded" && (
          <ul className="flex flex-col gap-3">
            <StatusRow label="Backend API" ok detail="Responding" />
            <StatusRow
              label="Configuration"
              ok={state.data.checks.config.ok}
              detail={
                state.data.checks.config.ok
                  ? "All required settings present"
                  : `Missing: ${state.data.checks.config.missing?.join(", ")}`
              }
            />
            <StatusRow
              label="Database (Supabase)"
              ok={state.data.checks.database.ok}
              detail={databaseDetail(state.data.checks.database)}
            />
          </ul>
        )}
      </div>
    </section>
  );
}

function databaseDetail(check: Check): string {
  if (check.ok) return `Connected · ${check.latency_ms} ms`;
  if (check.missing_tables?.length) {
    return `Tables not created yet: ${check.missing_tables.join(", ")} (run backend/migrations/001_init.sql)`;
  }
  return check.detail ?? check.error ?? "Unavailable";
}

function StatusRow({ label, ok, detail }: { label: string; ok: boolean; detail: string }) {
  return (
    <li
      className={`flex items-start gap-3 rounded-xl px-4 py-3 ${ok ? "bg-mint-100" : "bg-blush-100"}`}
    >
      <span
        aria-hidden
        className={`mt-1.5 size-2.5 shrink-0 rounded-full ${ok ? "bg-success" : "bg-danger"}`}
      />
      <div className="flex flex-col">
        <span className="font-medium text-ink">
          {label} <span className="sr-only">{ok ? "OK" : "problem"}</span>
        </span>
        <span className={`text-sm ${ok ? "text-ink" : "text-wine-700"}`}>{detail}</span>
      </div>
    </li>
  );
}
