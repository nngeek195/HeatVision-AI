"use client";

import { useEffect, useRef, useState } from "react";

import { api, ApiError, type JobEnvelope } from "@/lib/api";

export type JobState = { id: string | null; status: string; error?: string | null };
/** The fields of a job envelope this hook needs (heatmap and env_params envelopes both fit). */
export type JobLike = Pick<JobEnvelope, "job_id" | "status" | "error" | "cache_key">;
const ACTIVE = ["submitting", "pending", "submitted", "processing"];

/**
 * Start a (possibly paid) backend job and poll it until it finishes.
 * `onDone` receives the final envelope (cache_key etc.) once status is "completed".
 */
export function useJob(onDone: (env: JobLike) => void) {
  const [job, setJob] = useState<JobState | null>(null);
  const done = useRef(onDone);
  useEffect(() => {
    done.current = onDone;
  }, [onDone]);

  useEffect(() => {
    if (!job?.id || !ACTIVE.includes(job.status)) return;
    const id = job.id;
    const timer = setInterval(() => {
      api.job(id).then((env) => {
        setJob((j) => (j && j.id === id ? { ...j, status: env.status, error: env.error } : j));
        if (env.status === "completed") done.current(env);
      }).catch(() => { /* transient: retry next tick */ });
    }, 3000);
    return () => clearInterval(timer);
  }, [job]);

  async function start(run: () => Promise<JobLike>) {
    setJob({ id: null, status: "submitting" });
    try {
      const env = await run();
      setJob({ id: env.job_id, status: env.status, error: env.error });
      if (env.status === "completed") done.current(env);
    } catch (err) {
      setJob({ id: null, status: "failed", error: err instanceof ApiError ? err.message : "Could not start the request." });
    }
  }

  const running = !!job && ACTIVE.includes(job.status);
  return { job, running, start, reset: () => setJob(null) };
}
