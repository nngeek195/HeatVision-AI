-- HeatVision AI — initial schema (Phase 1)
--
-- HOW TO APPLY: Supabase dashboard -> SQL Editor -> New query -> paste this
-- whole file -> Run. It is idempotent (safe to run more than once).
--
-- Backend-only tables. Row Level Security is enabled with NO policies, so the
-- browser-facing Supabase roles (anon, authenticated) cannot read or write them.
-- The backend uses the project's secret key (service_role), which bypasses RLS.

-- Cached FortyGuard results. Historical results are immutable, so one row per
-- unique normalised request is reused instead of spending credits again.
CREATE TABLE IF NOT EXISTS public.api_results (
    id              bigserial PRIMARY KEY,
    cache_key       text        NOT NULL UNIQUE,  -- sha256 of normalised request
    endpoint        text        NOT NULL,         -- e.g. '/v1/heatmap'
    request_payload jsonb       NOT NULL,
    response        jsonb       NOT NULL,
    activity_id     text,
    created_at      timestamptz NOT NULL DEFAULT now()
);

-- Asynchronous FortyGuard tasks we submitted (submit -> poll -> store).
-- Persisting activity_id means a page refresh never re-submits a paid task.
CREATE TABLE IF NOT EXISTS public.api_jobs (
    id           uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    cache_key    text        NOT NULL,
    endpoint     text        NOT NULL,
    activity_id  text,
    status       text        NOT NULL DEFAULT 'pending'
                 CHECK (status IN ('pending', 'submitted', 'processing', 'completed', 'failed')),
    error        text,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS api_jobs_cache_key_idx ON public.api_jobs (cache_key);

-- Every live, credit-consuming call, for budget enforcement and monitoring.
CREATE TABLE IF NOT EXISTS public.credit_ledger (
    id                 bigserial   PRIMARY KEY,
    endpoint           text        NOT NULL,
    activity_id        text,
    credits_estimated  integer     NOT NULL CHECK (credits_estimated >= 0),
    status             text        NOT NULL,  -- outcome as reported by FortyGuard
    created_at         timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS credit_ledger_created_at_idx ON public.credit_ledger (created_at);

ALTER TABLE public.api_results   ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.api_jobs      ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.credit_ledger ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.api_results, public.api_jobs, public.credit_ledger FROM anon, authenticated;
REVOKE ALL ON SEQUENCE public.api_results_id_seq, public.credit_ledger_id_seq FROM anon, authenticated;

GRANT SELECT, INSERT, UPDATE, DELETE ON public.api_results, public.api_jobs, public.credit_ledger TO service_role;
GRANT USAGE, SELECT ON SEQUENCE public.api_results_id_seq, public.credit_ledger_id_seq TO service_role;

-- Ask the Data API to pick up the new tables immediately.
NOTIFY pgrst, 'reload schema';
