/**
 * Confirmed paid work started from the assistant or the Reports tab.
 *
 * The assistant can only *propose* paid work; these helpers run it after the user's click,
 * through the normal backend routes (which apply the credit guard, caching and rate limits).
 */

import { api, API_BASE_URL, ApiError, type JobEnvelope, type PaidItem } from "@/lib/api";

const ENV_ROUTE = /^\/api\/heatmap\/[0-9a-f]{64}\/environment$/;

/** Only these HeatVision routes may be called with a model-proposed body. */
export function isAllowedPaidEndpoint(endpoint: string): boolean {
  return endpoint === "/api/heatmap/area" || ENV_ROUTE.test(endpoint);
}

export const totalCredits = (items: Pick<PaidItem, "credits">[]) => items.reduce((sum, i) => sum + i.credits, 0);

/** Absolute URL for a backend-relative report link; rejects anything but our own report route. */
export function reportHref(url: string): string | null {
  return /^\/api\/reports\/[0-9a-f]{32}\.pdf$/.test(url) ? `${API_BASE_URL}${url}` : null;
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Start one paid job and wait until it completes. Cached results return immediately (free). */
export async function runPaidItem(item: Pick<PaidItem, "endpoint" | "body">, pollMs = 3000): Promise<JobEnvelope> {
  if (!isAllowedPaidEndpoint(item.endpoint)) throw new ApiError("This action is not allowed.", 0);
  let env = await api.startPaid(item.endpoint, item.body);
  while (env.status !== "completed") {
    if (env.status === "failed") throw new ApiError(env.error ?? "FortyGuard could not complete this request.", 0);
    if (!env.job_id) throw new ApiError("The request did not start.", 0);
    await sleep(pollMs);
    env = await api.job(env.job_id);
  }
  return env;
}

/** Run items one after another (keeps within FortyGuard's pacing); reports progress after each. */
export async function runPaidItems(items: PaidItem[], onProgress?: (done: number, total: number) => void,
                                   pollMs = 3000): Promise<void> {
  for (let i = 0; i < items.length; i++) {
    onProgress?.(i, items.length);
    await runPaidItem(items[i], pollMs);
  }
  onProgress?.(items.length, items.length);
}
