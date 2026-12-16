-- HeatVision AI — Phase 2: store each job's request payload.
--
-- HOW TO APPLY: Supabase dashboard -> SQL Editor -> New query -> paste this
-- whole file -> Run. Idempotent (safe to run more than once).
--
-- Why: if the backend restarts while a paid FortyGuard task is running, the job
-- can resume polling with its activity_id and still store the result in
-- api_results (which needs the request payload) instead of losing the credits.

ALTER TABLE public.api_jobs ADD COLUMN IF NOT EXISTS request_payload jsonb;

-- Ask the Data API to pick up the new column immediately.
NOTIFY pgrst, 'reload schema';
