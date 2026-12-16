/** Typed client for the HeatVision backend. The browser never talks to FortyGuard directly. */

/** "today 4,220 of 84,400", or "today 4,220, no daily limit" when the backend has no daily cap. */
export function todayBudget(spent: number, cap: number | null): string {
  return cap == null
    ? `today ${spent.toLocaleString()}, no daily limit`
    : `today ${spent.toLocaleString()} of ${cap.toLocaleString()}`;
}

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8010";

export type DateTimeSpec =
  | { start_date: string; filter_type: 3 }
  | { start_date: string; filter_type: 1; start_time: string }
  | { start_date: string; filter_type: 4; end_date: string };

export type AnalyticType = "tcm" | "time_of_measure" | "exceedance" | "persistence";

export type TemperatureStats = { minimum: number; maximum: number; mean: number; standard_deviation: number };

export type ShowcaseArea = {
  id: string; city: string; state: string; latitude: number; longitude: number;
  size_km: number; date: string; cache_key: string; cached: boolean;
};

export type DryRun = {
  cache_key: string; cached: boolean; running_job_id: string | null; stored_at: string | null;
  estimated_credits: number; area_km2: number; granularity_m: number;
  aoi: GeoJSON.FeatureCollection;
  daily_budget: { spent_today_estimated: number; daily_cap: number | null; within_cap: boolean };
};

export type JobEnvelope = {
  job_id: string | null; status: "pending" | "submitted" | "processing" | "completed" | "failed";
  endpoint: string; cache_key: string | null; cached: boolean; activity_id: string | null;
  error: string | null; summary: { n_tiles: number; temperature_stats: TemperatureStats | null } | null;
  source: string;
};

export type CompactHeatmap = {
  cache_key: string; activity_id: string | null; stored_at: string | null; analytic_type: string;
  date_time: DateTimeSpec; granularity_m: number; aoi: GeoJSON.FeatureCollection; units: string;
  fields: string[]; tiles: number[][]; n_tiles: number; bounds: [number, number, number, number];
  stats: { temperature_stats?: TemperatureStats }; source: string;
};

export type Place = {
  name: string; display_name: string; latitude: number; longitude: number;
  bbox: [number, number, number, number] | null; kind: string | null;
};

export type Credits = {
  plan_type: string | null; credits_remaining: number | null; credits_reset_date: string | null;
  daily_cap: number | null; spent_today_estimated: number;
};

export type AreaRequest = {
  latitude: number; longitude: number; size_km: 4 | 8 | 10; date_time: DateTimeSpec;
  analytic_type?: AnalyticType; threshold?: number; direction?: "above" | "below";
};

export type Spot = {
  rank: number; n_tiles: number; area_km2: number; mean: number; peak: number;
  difference_from_area_mean: number; centroid: { latitude: number; longitude: number };
  bounds: [number, number, number, number]; tiles: number[][];
  touches_data_boundary: boolean; weak: boolean;
};

export type DataBoundary = {
  orientation: "east-west" | "north-south"; from_position: number; to_position: number;
  width_tiles: number; total_step: number; min_consistency: number; pairs_per_line: number;
  typical_neighbour_difference: number;
};

export type Analysis = {
  cache_key: string; field: string; units: string; provenance: "derived";
  method: { hot_threshold: number; hot_percentile: number; cool_threshold: number; cool_percentile: number;
            min_cluster_tiles: number; weak_spot_threshold: number };
  area_mean: number; n_tiles: number; low_contrast: boolean;
  hotspots: Spot[]; coolspots: Spot[]; data_boundaries: DataBoundary[];
};

export type EnvAnchor = {
  tile: number[]; tile_centre: { latitude: number; longitude: number };
  temperature_c: number; source: string; date: string; map_cache_key: string;
};

export type EnvDryRun = {
  cache_key: string; cached: boolean; running_job_id: string | null; estimated_credits: number;
  anchor: EnvAnchor; daily_budget: { spent_today_estimated: number; daily_cap: number | null; within_cap: boolean };
};

export type EnvResult = {
  metadata: { timezone: string; timezone_offset_hours: number;
              time_range: { start: string; end: string; interval: string; count: number }; timestamps: string[] };
  locations: {
    lat: number; lon: number; elevation: number | null; temperature: number;
    parameters: Record<string, (number | null)[]>;
    solar_irradiance?: { clear_sky?: { ghi: number; dni: number; dhi: number }; description?: string };
  }[];
};

export type EnvEnvelope = Omit<JobEnvelope, "summary"> & { result: EnvResult | null; anchor?: EnvAnchor };

export type RelatedMap = {
  cache_key: string; stored_at: string; date_time: DateTimeSpec; analytic_type: AnalyticType;
  threshold: number | null; direction: string | null;
};

export type Comparison = {
  provenance: "derived"; field: string;
  a: { cache_key: string; date_time: DateTimeSpec; min: number; mean: number; max: number; n_tiles: number };
  b: { cache_key: string; date_time: DateTimeSpec; min: number; mean: number; max: number; n_tiles: number };
  change: { min: number; mean: number; max: number };
  matched_tiles: number; difference_stats: { min: number; mean: number; max: number } | null;
  difference_tiles: number[][];
};

// ---------------------------------------------------------------- Phase 5

export type ReportTemplateId = "overview" | "over_time" | "hotspot_brief";
export type ReportTemplate = { id: ReportTemplateId; title: string; description: string };

export type ReportParams = {
  template: ReportTemplateId; label?: string; unit?: "F" | "C"; cache_key?: string;
  metric?: "average_temperature" | "max_temperature" | "min_temperature";
  latitude?: number; longitude?: number; size_km?: 4 | 8 | 10; target_date?: string;
  days_before?: number; days_after?: number;
};

/** One piece of paid data a report or the assistant needs; `endpoint` is a HeatVision route. */
export type PaidItem = {
  kind: "map" | "conditions" | "period_analysis"; label: string; endpoint: string;
  body: Record<string, unknown>; credits: number; date?: string;
};

export type ReportPlan = {
  ready: boolean; error?: string; missing_required: PaidItem[]; missing_optional: PaidItem[];
  notes: string[]; estimated_credits: number; estimated_credits_with_optional?: number;
};

export type ReportMeta = {
  report_id: string; template: ReportTemplateId; title: string; pages: number; size_kb: number;
  created_at: string; url: string;
};

export type ChatMessage = { role: "user" | "assistant"; content: string };

export type ChatContext = {
  unit: "F" | "C";
  map?: { cache_key: string; label: string; date_time: DateTimeSpec; size_km: 4 | 8 | 10 | null };
  selection?: { latitude: number; longitude: number; label: string };
};

export type ShowAreaAction = {
  type: "show_area"; latitude: number; longitude: number; size_km: 4 | 8 | 10; date: string;
  hour: string | null; label: string;
};
export type OpenTabAction = { type: "open_tab"; tab: "summary" | "hotspots" | "environment" | "time" };
export type UiAction =
  | ShowAreaAction
  | OpenTabAction
  | { type: "select_spot"; kind: "hot" | "cool"; rank: number };

export type ChatAction =
  | UiAction
  | { type: "confirm_paid"; kind: PaidItem["kind"]; summary: string; credits: number; endpoint: string;
      body: Record<string, unknown>; after: UiAction | null; within_daily_cap: boolean }
  | { type: "report"; url: string; title: string; pages: number }
  | { type: "report_needs_data"; params: ReportParams; missing: PaidItem[]; credits: number; notes: string[] };

export type ChatReply = { reply: string; actions: ChatAction[]; tools_used: string[]; tokens: number };

/** Error carrying the backend's human-readable message. */
export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly code?: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let resp: Response;
  try {
    resp = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
      cache: "no-store",
    });
  } catch {
    throw new ApiError("HeatVision is temporarily unreachable. Please check your connection and try again in a moment.", 0);
  }
  const body = await resp.json().catch(() => null);
  if (!resp.ok) {
    const detail = body?.detail;
    const message = typeof detail === "string" ? detail
      : Array.isArray(detail) ? String(detail[0]?.msg ?? "Invalid request").replace(/^Value error, /, "")
      : `Request failed (HTTP ${resp.status})`;
    throw new ApiError(message, resp.status, body?.error);
  }
  return body as T;
}

export const api = {
  showcase: () => request<ShowcaseArea[]>("/api/showcase"),
  credits: () => request<Credits>("/api/credits"),
  geocode: (q: string, signal?: AbortSignal) =>
    request<{ results: Place[]; attribution: string }>(`/api/geocode?q=${encodeURIComponent(q)}`, { signal }),
  dryRun: (body: AreaRequest, signal?: AbortSignal) =>
    request<DryRun>("/api/heatmap/area?dry_run=true", { method: "POST", body: JSON.stringify(body), signal }),
  generate: (body: AreaRequest) =>
    request<JobEnvelope>("/api/heatmap/area", { method: "POST", body: JSON.stringify(body) }),
  job: (id: string) => request<JobEnvelope>(`/api/jobs/${id}?include_result=false`),
  tiles: (cacheKey: string) => request<CompactHeatmap>(`/api/heatmap/${cacheKey}/tiles`),
  analysis: (cacheKey: string, field: string) =>
    request<Analysis>(`/api/heatmap/${cacheKey}/analysis?field=${encodeURIComponent(field)}`),
  envDryRun: (cacheKey: string, point: { latitude: number; longitude: number }) =>
    request<EnvDryRun>(`/api/heatmap/${cacheKey}/environment?dry_run=true`, { method: "POST", body: JSON.stringify(point) }),
  environment: (cacheKey: string, point: { latitude: number; longitude: number }) =>
    request<EnvEnvelope>(`/api/heatmap/${cacheKey}/environment`, { method: "POST", body: JSON.stringify(point) }),
  related: (cacheKey: string) => request<RelatedMap[]>(`/api/heatmap/${cacheKey}/related`),
  compare: (a: string, b: string, field: string) =>
    request<Comparison>(`/api/compare?a=${a}&b=${b}&field=${encodeURIComponent(field)}`),
  chat: (messages: ChatMessage[], context: ChatContext) =>
    request<ChatReply>("/api/chat", { method: "POST", body: JSON.stringify({ messages, context }) }),
  reportTemplates: () => request<ReportTemplate[]>("/api/reports/templates"),
  reportPrepare: (params: ReportParams) =>
    request<ReportPlan>("/api/reports/prepare", { method: "POST", body: JSON.stringify(params) }),
  reportGenerate: (params: ReportParams) =>
    request<ReportMeta>("/api/reports/generate", { method: "POST", body: JSON.stringify(params) }),
  /** Start a confirmed paid job on one of the allowed HeatVision routes (see lib/paid.ts). */
  startPaid: (endpoint: string, body: Record<string, unknown>) =>
    request<JobEnvelope>(endpoint, { method: "POST", body: JSON.stringify(body) }),
};
