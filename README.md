# HeatVision AI

A public urban temperature intelligence platform for exploring urban heat, environmental conditions, temperature hotspots, historical patterns, and AI-generated reports.

## Project Status

| Item | Status |
|---|---|
| Project | HeatVision AI |
| Development status | All planned phases (0–6) complete and approved. Raw-data routes restricted (owner decision). **Not deployed.** AI assistant now runs on **Claude** (`claude-opus-5-5`), verified live |
| Current phase | Post-Phase 6: assistant switched from Qwen to Claude (user request); **waiting for review** |
| Current approval | Phases 0–6 approved (Phase 6 completion approved 2026-12-16: "yes approved, restrict the raw-data routes") |
| Next phase | All planned phases are done. Next: owner review, the [pre-launch checklist](DEPLOYMENT.md#7-pre-launch-checklist), and a separate explicit approval before any public deployment |

## Product Vision

HeatVision AI aims to make urban temperature intelligence accessible through an interactive map, useful environmental insights, historical analysis, an AI assistant, and downloadable reports.

The initial focus is on supported US locations using verified FortyGuard data.

## Core Features

- Location search and supported geolocation.
- Interactive urban temperature heatmap.
- Temperature statistics and hotspot identification.
- Historical temperature analysis where available.
- Environmental parameters where supported.
- AI chatbot grounded in actual data.
- Downloadable PDF reports.
- Responsive premium web interface.

## Design Direction

The visual identity is based on:

- Wine on Blush.
- Slate on Mint.

The interface should be premium, modern, accessible, and consistent across all pages.

### Design System (Phase 3)

Tokens live in `frontend/app/globals.css` (CSS variables exposed to Tailwind v4 via `@theme`).

**Colours**

| Token | Value | Use |
|---|---|---|
| `wine-900` / `wine-700` / `wine-500` | `#4a1328` / `#6b1d3a` / `#8e2b50` | Brand: headings, primary button, eyebrow text, focus ring, area outline |
| `blush-50` / `blush-100` / `blush-200` | `#fdf5f6` / `#f8e5e8` / `#f0cfd5` | Canvas, neutral badges, error notices |
| `slate-900` / `slate-700` / `slate-500` | `#1e292f` / `#2e3c45` / `#4f5f69` | Body text (`ink`), secondary buttons, secondary text (`ink-soft`) |
| `mint-50` / `mint-100` / `mint-700` | `#f1faf6` / `#ddf3ea` / `#1f6b4a` | "Saved / free / measured" states (`success`) |
| `surface` / `line` / `line-strong` | `#ffffff` / slate 14% / slate 28% | Cards, borders |
| `warning-bg` / `warning-ink`, `danger` | `#fff4dc` / `#7a4a00`, `#9b1c2e` | Budget notices, errors |

**Heat scale** (`frontend/lib/heat-scale.ts`) is never a brand colour. It is a single-hue orange sequential ramp (OKLCH hue ≈ 48°, light to dark), generated and checked with the dataviz validator: lightness strictly decreasing, hue spread 1°, adjacent ΔL ≥ 0.06.

`#febd9b → #ff8f52 → #ea6a04 → #c15602 → #9a4300 → #6d3717`

The lightest step (`#fee5d9`) is dropped so cool tiles stay visible over the basemap. Colours are stretched to each map's own range, and the legend always prints the real min, max and spread, so small differences aren't over-read.

**Typography:** Fraunces (display serif, headings), Geist (UI/body), Geist Mono with tabular numbers (values).
**Radii:** 8/12/16/24 px. **Shadows:** `--shadow-card`, `--shadow-float`. **Spacing:** Tailwind 4 px scale. **Focus:** 2 px wine-500 ring. **Motion:** reduced-motion respected.

**Components** (`frontend/components/ui/`): `Button` (primary/secondary/outline/ghost, sm/md/lg/icon), `Badge` (neutral/success/info/warning), `Segmented` (a native radio group, keyboard accessible).

**Contrast check (2026-12-16):** all 18 text pairs used in the UI pass WCAG AA (12 at AAA). The lowest are the success badge (5.55:1) and secondary text on canvas (6.17:1). Non-text elements (map outline 10.06:1, focus ring 7.49:1) pass 3:1. See the Testing Record.

**Phase 0 note: candidate core colours.** These are proposals only. The full design system (tokens, typography, spacing, components) is built in Phase 3. Contrast was calculated with the WCAG 2.x relative-luminance formula. See [Testing Record](#testing-record).

| Pair | Foreground | Background | Contrast | WCAG |
|---|---|---|---|---|
| Wine on Blush | `#6B1D3A` | `#F8E5E8` | 9.33 : 1 | AAA |
| Slate on Mint | `#2E3C45` | `#DDF3EA` | 9.78 : 1 | AAA |
| Wine on White | `#6B1D3A` | `#FFFFFF` | 11.28 : 1 | AAA |
| Slate on White | `#2E3C45` | `#FFFFFF` | 11.36 : 1 | AAA |

Design rule: Wine and Blush are for brand and the interface. **They are not used in the temperature colour scale.** The heatmap gets its own perceptually uniform sequential scale, plus a colour-blind-safe check, so that red-ish brand colours are never mistaken for temperature values.

## Technology Stack

Proposed in Phase 0, approved with Phase 0 on 2026-12-15. Rows marked *In use* were installed in Phase 1. See [Proposed Architecture](#proposed-architecture).

| Layer | Choice | Status |
|---|---|---|
| Frontend | Next.js 16.5.1 (App Router) + React 19.3 + TypeScript + Tailwind CSS 4.3 | **In use** (Phase 1) |
| UI components | shadcn/ui-pattern components written in-repo (`class-variance-authority` + `tailwind-merge` + `clsx`), `lucide-react` icons | **In use** (Phase 3). Radix not needed yet (native accessible controls) |
| Map | MapLibre GL JS 6.22 + OpenFreeMap "positron" basemap (free, no key) | **In use** (Phase 3) |
| Charts | Recharts 3.11 (`responsive` charts) | **In use** (Phase 4) |
| Backend | Python 3.12 + FastAPI 0.168 + Pydantic 2.14 + pydantic-settings + HTTPX 0.29 + Uvicorn | **In use** (Phase 1) |
| Storage | **Supabase (managed PostgreSQL)** for result cache, job tracking and credit ledger. The backend reaches it through the Supabase **Data API over HTTPS** with the secret key (see D11) | **In use.** Tables created 2026-12-16 |
| Spatial maths | Shapely (server-side, small tile sets) | Proposed |
| PDF and report charts | ReportLab 5.1 (layout, tables) + matplotlib 3.11 (charts, map images, `Agg` backend) | **In use** (Phase 5) |
| AI model | **Claude `claude-opus-5-5`** via the official `anthropic` SDK (Messages API); Qwen (`qwen4-35b-a3b`, OpenAI-compatible) kept as an alternative | Claude **verified live 2026-12-16** (tool loop, grounded answers). Qwen verified 2026-12-15, then blocked (`Arrearage`) |
| Redis / PostGIS | Not proposed for now (not justified yet) | Deferred |
| Containers | Docker images (`python:3.12-slim-bookworm`, `node:20-alpine`, non-root) + `docker-compose.yml` for a production-like local run | **In use** (Phase 6) |
| CI | GitHub Actions (`.github/workflows/ci.yml`): lint, tests, types, build, audits, image builds; no secrets | **Added** (Phase 6); runs on push |
| Quality tooling | `ruff` (lint incl. bandit security rules), `pip-audit`, `npm audit` | **In use** (Phase 6, dev-only) |

## Getting Started (run the demo)

Prerequisites: Python 3.10+, Node.js 20.9+ and npm. A filled-in `.env` at the project root (copy `.env.example`).

```bash
# one-time Supabase setup (see "Supabase setup" below), then:
./scripts/dev.sh
```

- Frontend: <http://localhost:3010>, the HeatVision map (search, geolocation, area/date controls, ready-made maps). System health is at <http://localhost:3010/status>.
- Backend: <http://localhost:8010>. API docs at `/docs`, liveness at `/health`, readiness at `/health/ready`.
- The first run creates the Python venv and installs npm packages automatically. Stop with **Ctrl+C**; both servers shut down.
- Ports 8010/3010 were chosen because 8000/3000 are often used by other projects. Override with `BACKEND_PORT=8020 FRONTEND_PORT=3020 ./scripts/dev.sh`. The script refuses to start if a port is busy.

**Supabase setup (one time):**
1. Supabase dashboard → *Project Settings → API Keys* → copy a **secret key** (`sb_secret_…`). Add it to `.env` as `SUPABASE_SECRET_KEY=...`. It stays on the server and is never sent to the browser.
2. Supabase dashboard → *SQL Editor* → paste the contents of `backend/migrations/001_init.sql` → *Run*. It is safe to run more than once.
3. Reload <http://localhost:3010>. All three rows should be green.

**Useful commands:**

| Task | Command (from project root) |
|---|---|
| Backend tests | `cd backend && .venv/bin/python -m pytest -q` |
| Frontend lint / types / unit tests / build | `cd frontend && npm run lint && npm run typecheck && npm test && npm run build` |
| (Re)generate showcase maps (spends credits for any not yet cached) | `cd backend && .venv/bin/python -m scripts.generate_showcase` |
| Re-verify FortyGuard plan and Qwen (makes live calls; the usage call is free, Qwen costs a few tokens) | `cd backend && .venv/bin/python -m scripts.verify_services` |
| Phase 5 live tests (`mcp-free`, `reports-free` are free; `over-time-phoenix` spends credits only for missing days) | `cd backend && .venv/bin/python -m scripts.phase5_live_test mcp-free reports-free` |
| Backend lint and dependency audit | `cd backend && .venv/bin/ruff check app tests scripts && .venv/bin/pip-audit -r requirements.txt` |
| Production-like local run (Docker; ports 3020/8020) | `docker compose up --build` (slow container network? see the comment at the top of `docker-compose.yml`) |
| Deploying | See **[DEPLOYMENT.md](DEPLOYMENT.md)** (not deployed; needs explicit approval) |

## Repository Structure

Current state as of Phase 1 (2026-12-15):

```
HeatVision-AI/
├── .env / .env.example               # secrets (git-ignored) / template with names only
├── backend/
│   ├── app/
│   │   ├── main.py                   # FastAPI app factory, CORS
│   │   ├── config.py                 # typed settings from root .env (secrets masked)
│   │   ├── api/health.py             # /health, /health/ready
│   │   └── storage/supabase.py       # Supabase Data API access + readiness check
│   ├── migrations/001_init.sql       # tables + RLS (run in Supabase SQL Editor)
│   ├── scripts/verify_services.py    # FortyGuard usage + Qwen verification
│   ├── tests/                        # pytest (no network, no credits)
│   └── requirements*.txt
├── frontend/                         # Next.js app (status page only so far)
│   ├── app/ (layout.tsx, page.tsx, globals.css)
│   └── components/system-status.tsx
├── scripts/
│   ├── dev.sh                        # start backend + frontend
│   └── check_fortyguard.py, test_*.py  # pre-Phase 0 manual probes (unchanged)
└── evaluation/api/
    ├── results/                      # first_heatmap.json, phase1_verification.json
    └── temperature-api-quickstart/   # official repo, git-ignored reference
```

*Earlier snapshot.* State as of Phase 0 (2026-12-15):

```
HeatVision-AI/
├── CLAUDE.md                         # project instructions
├── README.md                         # this progress record
├── .gitignore                        # ignores .env, .env.*, .venv/, caches
├── .env                              # local secrets (git-ignored; NOT committed)
├── backend/
│   └── .venv/                        # Python 3.12 venv (git-ignored); no app code yet
├── scripts/                          # early manual API checks (pre-Phase 0)
│   ├── check_fortyguard.py           # calls usage endpoint via official client
│   ├── test_heatmap.py               # live heatmap call, saves result JSON
│   └── test_environmental.py         # live env_params call (no saved result found)
└── evaluation/
    └── api/
        ├── results/
        │   └── first_heatmap.json    # only saved live API result
        └── temperature-api-quickstart/   # official FortyGuard repo (MIT), nested git clone
```

Proposed target structure (Phase 0 proposal; Phase 1 created the skeleton above, and the remaining folders arrive in later phases):

```
HeatVision-AI/
├── backend/                 # FastAPI service
│   ├── app/
│   │   ├── main.py          # app factory, health checks
│   │   ├── config.py        # pydantic-settings, reads env vars
│   │   ├── api/             # route modules (heatmap, env, search, chat, reports)
│   │   ├── integrations/    # fortyguard/, qwen/, mcp/, geocoding/
│   │   ├── services/        # caching, credit budget, analytics, hotspots
│   │   ├── models/          # Pydantic schemas mirroring verified API shapes
│   │   └── storage/         # SQLAlchemy models, migrations
│   ├── tests/
│   └── pyproject.toml
├── frontend/                # Next.js app
│   ├── app/  components/  lib/  styles/
│   └── package.json
├── evaluation/              # kept as read-only reference (unchanged)
├── scripts/                 # kept; manual API probes
├── .env.example             # names only, no values
└── README.md
```

## Development Progress

### Phase 0 — Repository Audit and Architecture

**Status:** Complete. **Approved by user on 2026-12-15.**
**Date:** 2026-12-15

**Objectives:**
- Inspect the current repository.
- Review official FortyGuard materials.
- Review existing API tests and outputs.
- Verify available integrations.
- Propose the technical architecture.

**Completed work:**
1. Read `CLAUDE.md` and `README.md` in full.
2. Inventoried the repository. Confirmed that `.env` is git-ignored (`git check-ignore` matched `.gitignore:1`) and so is `backend/.venv` (`.gitignore:5`). Only the **names** of the environment variables were inspected, never the key values.
3. Read the official quickstart: `README.md`, `fortyguard/client.py`, `exceptions.py`, `samples.py`, `requirements.txt`, `.env.example`, `.gitignore`, and all endpoint notebooks `00`–`05`. Grepped the use-case notebooks for credit and limit notes.
4. Reviewed the three existing scripts and the single saved live result, `evaluation/api/results/first_heatmap.json`. Also inspected the cached official responses bundled in the quickstart's `data/` folder.
5. Reviewed the official FortyGuard documentation at `docs-api.fortyguard.com` (endpoint catalogue, credit costs, Known Limitations, MCP Overview, Quickstart, Client Setup, Authentication, Tools, Troubleshooting). The site is a JavaScript single-page app, so its compiled bundle was downloaded to a temporary folder, searched as plain text, never executed, and then deleted.
6. Reviewed the FortyGuard pricing page and Terms of Service (effective 2026-10-01, updated 2026-11-10).
7. Searched public sources about the Qwen model and endpoint.
8. Checked local tool versions.
9. Calculated contrast ratios for the candidate colour palette.

**No new FortyGuard or Qwen API requests were made during Phase 0. No credits were spent.**

**Files changed:**
- `README.md`: this update. It is the only file modified.
- No code was created or changed. `scripts/`, `evaluation/`, `.gitignore`, `.env` and `backend/.venv` are untouched.

**Tests and results:** See [Testing Record](#testing-record).

**Findings and decisions:** See [API Evaluation Findings](#api-evaluation-findings), [Proposed Architecture](#proposed-architecture) and [Technical Decisions](#technical-decisions).

**Known issues:** See [Known Issues and Limitations](#known-issues-and-limitations).

**Approval:** Approved 2026-12-15. The user's reply: "this is just a demo, so make this project what I can execute… If you need a database use Supabase… let's continue work".

**User decisions recorded at approval (2026-12-15):**
- **Scope:** this is a **demo** project. It must be easy for the user to run locally. Production hardening stays lightweight but secrets and credit safety are still enforced.
- **Database:** use **Supabase**. This supersedes D3 (SQLite). Supabase connection details are in `.env`.
- Open decisions not answered explicitly are taken as the ★ recommended defaults for the demo: OpenFreeMap basemap, Nominatim geocoding via the backend, °F with °C shown alongside. The plan tier and credit budget will be confirmed by the usage check in Phase 1.

---

### Phase 1 — Project Foundation

**Status:** **Complete (2026-12-16).** Implemented and tested 2026-12-15, after the user approved it ("yes go ahead with phase 1"). The Supabase setup step was finished by the user on 2026-12-16: secret key added, migration run in the SQL Editor. All readiness checks are now green. Awaiting the user's review before Phase 2.

**Objectives:** a runnable demo skeleton. One documented command starts the backend and frontend. Health checks prove the configuration, Supabase connectivity and API reachability, with no paid calls.

**Planned changes:**
1. `backend/`: FastAPI app (`app/main.py`, `app/config.py` via pydantic-settings reading the root `.env`), `/health` and `/health/ready`. Readiness checks that required variables are present and runs `SELECT 1` against Supabase. It never calls paid APIs. Structured logging redacts secrets. `pyproject.toml`/`requirements.txt`, pytest tests.
2. **Supabase:** the backend connects server-side via PostgreSQL (SQLAlchemy + psycopg) using the database password.
   - Commit a SQL migration (`backend/migrations/001_init.sql`) with tables `api_results` (cache), `api_jobs` (activity tracking) and `credit_ledger`.
   - **Row Level Security enabled with no public policies**, so the publishable key in the browser cannot read or write them.
   - Apply the migration and verify it.
3. `frontend/`: Next.js + TypeScript + Tailwind skeleton with a simple status page that shows backend health. No fake data. The browser talks only to our backend; it does not need Supabase keys.
4. **Config hygiene:**
   - `.env.example` lists variable names only.
   - Rename `NEXT_PUBLIC_SUPABASE_PASSWORD` to `SUPABASE_DB_PASSWORD`. Next.js exposes any `NEXT_PUBLIC_*` variable to the browser, so the current name would publish the password.
   - Extend `.gitignore` with `node_modules/`, `.next/`, `outputs/` and the nested quickstart clone.
5. **Run scripts:** `scripts/dev.sh` (start both services) plus setup and run instructions in this README.
6. **Verification calls**, low cost, included in this approval:
   - FortyGuard usage endpoint, to record the plan tier and remaining credits.
   - Qwen `GET /models` plus one tiny chat completion, to confirm the model ID and tool calling.

**Expected outcome:**
- `scripts/dev.sh` launches both apps.
- `/health/ready` reports green for config and Supabase.
- Backend tests pass.
- The FortyGuard plan and Qwen availability are recorded here with real results.

**Earlier draft of scope (kept for history):**
- Create the `backend/` FastAPI skeleton: config via environment variables, `/health` (liveness) and `/health/ready` (checks that config is present and the DB is reachable, without calling paid APIs), structured logging that never logs secrets, and a pytest setup.
- Create the `frontend/` Next.js + TypeScript + Tailwind skeleton with a placeholder page that calls the backend health endpoint. No fake data.
- Add `.env.example` (variable names only), and extend `.gitignore` (Node `node_modules/`, `.next/`, SQLite DB files, `outputs/`).
- Run **two low-cost verification calls**, only with approval:
  1. `scripts/check_fortyguard.py`: the usage endpoint, to learn our plan tier and remaining credits.
  2. Qwen `GET /models` plus one tiny chat completion, to confirm that the endpoint, model ID and tool-calling support work.
- Write developer setup instructions.

#### Phase 1 — what was actually done (2026-12-15)

**Completed work:**
1. **`.env` fix:** renamed `NEXT_PUBLIC_SUPABASE_PASSWORD` to `SUPABASE_DB_PASSWORD`. Only the name changed; the value is untouched.
2. **Backend** (`backend/`):
   - FastAPI app with typed settings. Secrets are `SecretStr`, so they are masked in repr and logs.
   - `/health` returns liveness.
   - `/health/ready` checks the required env vars and Supabase tables. It returns 503 with a precise reason when something is missing, and **never calls paid APIs**.
   - CORS is limited to the frontend origin.
3. **Supabase schema** (`backend/migrations/001_init.sql`):
   - `api_results` (result cache), `api_jobs` (async task tracking, status check constraint) and `credit_ledger`.
   - RLS is enabled with no policies, and all privileges are revoked from `anon`/`authenticated`, so **the browser's publishable key cannot touch these tables**. `service_role` is granted access.
4. **Frontend** (`frontend/`):
   - Next.js 16.5.1 scaffold with the foundation colour tokens.
   - A status page that calls `/health/ready` from the browser and shows real results. No temperature data and no placeholders presented as features.
   - Removed the template assets.
5. **`scripts/dev.sh`:** one command to install dependencies (first run) and start both servers. It checks that the ports are free, and cleanly stops both process groups on Ctrl+C.
6. **`.env.example`** (names only) and **`.gitignore`** additions: `node_modules/`, `.next/`, `outputs/`, `*.log`, the nested quickstart clone, and `.claude/settings.local.json`.
7. **Verification calls** (approved): `backend/scripts/verify_services.py`. The sanitised output is saved to `evaluation/api/results/phase1_verification.json`. Results are under [API Evaluation Findings §6](#6-phase-1-verification-results-2026-12-15).

**Deviation from plan: Supabase access method.**
- The plan was a direct PostgreSQL connection with the database password. **This is impossible on the development network.** TCP connections to ports 5432 and 6543 open, but the Postgres handshake never gets a reply. That was true for the direct host (IPv6) and for the `aws-0`/`aws-1` `eu-west-1` IPv4 poolers, both inside and outside the tool sandbox.
- HTTPS to the same Supabase project works (HTTP 401 in 0.74 s, which is expected without a key).
- **Resolution:** the backend uses the Supabase **Data API over HTTPS** (D11). This works on any network that allows HTTPS, including typical hosting.
- Consequences:
  1. The backend needs the project **secret key** (`SUPABASE_SECRET_KEY`), which is not yet in `.env`.
  2. Tables cannot be created over the Data API, so the migration must be run once in the Supabase **SQL Editor**.
- The SQLAlchemy/psycopg code and dependencies written for the original plan were removed, so no unused code was left behind.

**Files created:**
- `backend/app/{__init__,main,config}.py`, `backend/app/api/{__init__,health}.py`, `backend/app/storage/{__init__,supabase}.py`
- `backend/migrations/001_init.sql`
- `backend/scripts/{__init__,verify_services}.py`
- `backend/tests/{__init__,test_config,test_health}.py`
- `backend/requirements.txt`, `backend/requirements-dev.txt`
- `frontend/` (scaffold via `create-next-app@latest`). Our code is in `app/layout.tsx`, `app/page.tsx`, `app/globals.css` and `components/system-status.tsx`; `package.json` gained a `typecheck` script.
- `scripts/dev.sh`, `.env.example`
- `evaluation/api/results/phase1_verification.json`

**Files modified:** `.env` (one variable renamed), `.gitignore` (appended), `README.md`.
**Not modified:** `scripts/check_fortyguard.py`, `scripts/test_*.py`, `evaluation/api/temperature-api-quickstart/`.

**Commands run (main ones):**
- `backend/.venv/bin/pip install -r backend/requirements-dev.txt`
- `npx create-next-app@latest frontend --ts --tailwind --eslint --app --no-src-dir --use-npm --turbopack --skip-install --disable-git`
- `npm install` (took 13 minutes on this network)
- `python -m scripts.verify_services`
- `pytest -q`
- `npm run lint`, `next typegen && tsc --noEmit`, `npm run build`
- `./scripts/dev.sh` with curl smoke tests and a headless-Chrome screenshot
- Migration validation on a throwaway local PostgreSQL 16 cluster in `/tmp` (removed afterwards). Docker Hub was too slow to pull an image.

**Expected-outcome check:**

| Expected | Result |
|---|---|
| `scripts/dev.sh` launches both apps | ✅ Verified, with clean shutdown |
| `/health/ready` green for config and Supabase | ✅ **Green (2026-12-16)** after the user's Supabase setup. The status page shows Backend OK, Configuration OK, Database OK. |
| Backend tests pass | ✅ 11 passed |
| FortyGuard plan and Qwen availability recorded | ✅ See §6 |

### Phase 2 — FortyGuard API Integration

**Status:** **Complete and approved (2026-12-16).** Approved by the user before implementation ("yes go ahead with phase 2", including up to ~19,800 credits for live tests). Live tests spent **15,560 credits**, as estimated. Completion approved by the user: "yes approved, raise the limit to 100 km² and go ahead".

**Post-approval change (user decision, 2026-12-16):**
- `MAX_AOI_KM2` raised from 10 to **100 km²** (Premium allows ≤50 mi² ≈ 129 km²; the cost per request is unchanged).
- To keep responses manageable, a tile-count guard was added: `MAX_ESTIMATED_TILES` = **12,000**, estimated as area ÷ granularity². 100 km² is allowed at 100 m (~10,000 tiles); at 60 m the maximum is ~43 km².
- 2 tests added; `pytest -q` gives **69 passed**.

**Objectives:** call the documented FortyGuard endpoints from the backend safely. Every request is validated; identical requests are paid for once; credits are capped and logged; real behaviour is recorded.

**Completed work:**
1. **Request validation** (`app/integrations/fortyguard/models.py`). Rules mirror the official client and the docs' Known Limitations:
   - **Area of interest:** a GeoJSON Polygon, Feature, or single-feature FeatureCollection, normalised to the FeatureCollection FortyGuard expects (properties dropped, coordinates rounded to 6 decimals). The ring must be closed with no holes, at most 500 vertices, within approximate US boxes (contiguous US, Alaska, Hawaii), and at most **10 km²** (demo cap).
   - **Dates:** between 2021-01-01 and today (UTC), with the correct fields for each `filter_type` 1–4, and ranges of at most 31 days.
   - **Analysis options:** granularity 60/80/100; `analytic_type` tcm, time_of_measure, exceedance or persistence (threshold and direction required for the last two, dropped otherwise so the cache key stays stable).
   - **env_params:** a US point, a temperature between -60 and 60 °C, and analysis names from the documented list.
   - Unknown fields are rejected. Each request produces the exact FortyGuard payload plus a SHA-256 **cache key** computed from the normalised payload.
2. **Async FortyGuard client** (`app/integrations/fortyguard/client.py`): an HTTPX port of the official client.
   - Same endpoints, `api-key` header and submit → poll `/v1/status/{id}` flow; a 404 right after submitting is tolerated.
   - Up to 3 retries with backoff (honouring `Retry-After`) on 429/5xx and network errors.
   - Distinct errors for rejected requests (4xx, not charged), failed tasks (not charged), and timeouts (resumable).
3. **Credit guard** (`app/services/credit_guard.py`):
   - Daily cap of **42,200 credits per UTC day** (≈10 heatmaps), counting reserved, submitted and completed calls.
   - **Reserve floor of 100,000 credits**, using FortyGuard's live balance minus in-flight reservations.
   - **Fails closed** if the balance cannot be verified.
   - Every live call is a `credit_ledger` row: reserved → submitted → completed | failed | rejected.
   - All limits are configurable through environment variables (see `app/config.py`).
4. **Job service** (`app/services/jobs.py`):
   - Order of checks: saved result → identical running job (checked atomically with the reservation) → per-IP limit (5 new live jobs per hour; saved results don't count) → credit guard → background submit and poll → result stored in `api_results`.
   - **Restart-safe:** a job with a stored `activity_id` resumes polling on the next `GET /api/jobs/{id}` and is never re-submitted.
   - **Startup recovery** releases reservations that were never submitted after 10 minutes.
   - If the job row can't be written, its reservation is released.
5. **API routes** (`app/api/fortyguard.py`):
   - `POST /api/heatmap` and `POST /api/environment` return 200 with the result when it's saved, 202 with a `job_id` otherwise, 422 for invalid input, and 429 with a reason for budget or rate limits.
   - `GET /api/jobs/{job_id}` (UUID-validated).
   - `GET /api/credits`: plan, balance, today's estimated spend and limits. Subscription id and key are never exposed.
   - Every response envelope includes `"source": "FortyGuard Temperature API"`.
6. **Migration 002** (`api_jobs.request_payload`), applied by the user. The readiness check now also verifies required **columns**, not just tables.
7. **`scripts/import_existing_results.py`:** imported the pre-Phase 0 paid heatmap into the result cache and ledger (idempotent).
8. **`scripts/phase2_live_test.py`:** the approved live test through the running backend. It saves a statistics-only summary to `evaluation/api/results/phase2_live_tests.json`.

**Files created:**
- `backend/app/integrations/{__init__}.py`, `backend/app/integrations/fortyguard/{__init__,client,models}.py`
- `backend/app/services/{__init__,credit_guard,jobs,rate_limit}.py`
- `backend/app/api/fortyguard.py`
- `backend/migrations/002_job_payload.sql`
- `backend/scripts/{import_existing_results,phase2_live_test}.py`
- `backend/tests/{fakes,test_models,test_fortyguard_client,test_jobs,test_api}.py`
- `evaluation/api/results/phase2_live_tests.json`

**Files modified:**
- `backend/app/config.py` (credit, budget and limit settings)
- `backend/app/main.py` (lifespan: shared HTTP client, services, startup recovery)
- `backend/app/storage/supabase.py` (`SupabaseStore` helpers; column-aware readiness)
- `README.md`

**Commands run:**
- `pytest -q` (several times; final: **67 passed**)
- A mutation check (see the Testing Record)
- `python -m scripts.import_existing_results` (twice)
- `python -m scripts.phase2_live_test http://localhost:8010`
- Ledger reconciliation and a cached-response size check

**Expected-outcome check:**

| Expected | Result |
|---|---|
| Documented endpoints return real data | ✅ `/v1/heatmap` (single day and single hour) and `/v1/env_params` completed through our API |
| Repeat request served from cache, no credits | ✅ Step D: HTTP 200, `cached: true`, 0 s. FortyGuard `credits_used` unchanged. Also the earlier pre-Phase 0 heatmap: 200 cached, 0 credits |
| Time-zone question resolved | ✅ `start_time` is **local time of the AOI** (see API Findings §7) |
| Tests pass; real requests, responses and credits recorded | ✅ 67 passed. Spend: **15,560 credits**, exactly as estimated. Ledger total **19,780 = FortyGuard `credits_used` 19,780** |

### Phase 3 — Frontend and Interactive Map

**Status:** **Complete and approved (2026-12-16).** Approved before implementation ("yes go ahead with phase 3"). Completion approved: "yes approved, go ahead with phase 4". No substitute showcase cities were chosen, so the 8,440 remaining showcase credits stay unspent. Credits spent: **12,660** (3 showcase maps; the approved ceiling was 21,100).

**Objectives:** a polished, responsive main interface. Users find a US location (search or browser geolocation), choose a date (and optionally an hour), and see a FortyGuard temperature map with a clear legend, basic summary and data provenance. Everything runs on verified backend data.

**Planned changes:**
1. **Design system** (`frontend/`):
   - Documented tokens: Wine/Blush and Slate/Mint palette, neutrals, semantic colours, typography scale, spacing, radii, shadows, focus rings.
   - shadcn/ui components restyled with these tokens.
   - A separate, colour-blind-safe **sequential heat scale** (not brand colours). Contrast is checked for every text/background pair.
2. **Map:** MapLibre GL JS with **OpenFreeMap** basemap tiles (free, no key, OSM attribution).
   - FortyGuard tiles drawn as a fill layer coloured by temperature.
   - Hover/tap tooltip per tile, a legend with the actual min/max, and fit-to-area.
3. **Compact tile format** (backend): `GET /api/heatmap/{cache_key}/tiles` returns the tile grid as compact arrays (≈60 bytes per tile instead of ≈400), so 100 km² stays around 0.6 MB. It is computed from stored results and adds no credits.
4. **Location search:** backend `GET /api/geocode?q=` proxies **Nominatim** (OSM). It follows the usage policy: at most 1 request per second globally, results cached, US only (`countrycodes=us`), and a generic app User-Agent with no personal data. Input is validated.
5. **Browser geolocation**, with permission handling and a US check.
6. **Area selection:** a square centred on the chosen place, **snapped to a fixed grid** so nearby requests reuse the same cached map.
   - Size options: 4, 8 or 10 km sides (16/64/100 km²).
   - The 100 m granularity is chosen automatically within the tile guard.
7. **Date/time controls:** a date (2021 → today) plus either "full day" (min/avg/max) or "a specific hour" (local time, per the Phase 2 finding).
8. **Honest cost and status UX:**
   - Shows whether a map is already cached (free) or will use credits, before submitting.
   - Shows job progress, and budget or rate-limit messages exactly as the backend reports them.
   - A small credits indicator.
9. **Summary panel (basic):** area, tile count, min/mean/max and standard deviation straight from FortyGuard's `temperature_stats`, labelled as measured. Hotspots, history and environment come in Phase 4.
10. **Layout:** a full-bleed map with a side panel on desktop and a bottom sheet on mobile. Keyboard accessible, with visible focus and reduced-motion support.
11. **Curated showcase maps** (spends credits, **needs approval**): pre-generate up to **5 city maps** (single day, ~64 km², 100 m), for example Phoenix, Las Vegas, Houston, Miami and New York. That is ≤ 5 × 4,220 = **21,100 credits** (~2% of the balance). Visitors then see real data immediately, for free.

**Testing plan:**
- Backend pytest for the geocode proxy (mocked) and the compact tile format.
- Frontend lint, type-check and build.
- Vitest unit tests for the heat scale, grid snapping and formatting (new dev dependency).
- Headless-Chrome screenshots at desktop and mobile widths, reviewed for layout and contrast.
- End-to-end run against cached data.

**New dependencies (to be installed):**
- `maplibre-gl` (map)
- shadcn/ui and its usual helpers (`radix-ui`, `class-variance-authority`, `clsx`, `tailwind-merge`, `lucide-react` icons)
- `vitest` (dev)
- No paid services.

**Expected outcome:** opening http://localhost:3010 shows the HeatVision interface. Searching or locating a US place and choosing a date displays the real FortyGuard heatmap, with legend, summary and provenance, on desktop and mobile. Repeat views cost nothing.

#### Phase 3 — what was actually done (2026-12-16)

**Backend additions:**
1. `POST /api/heatmap/area`: a square of 4, 8 or 10 km (16/64/100 km²) around a point, **snapped to a grid** with step = size/4 (`app/services/areas.py`), so nearby requests share one cached map. `?dry_run=true` returns *cached?*, *running job?*, estimated credits, the area polygon and today's budget. It is free, with no side effects.
2. `GET /api/heatmap/{cache_key}/tiles`: **compact tiles** (`app/services/tiles.py`). Each tile becomes `[west, south, east, north, avg, min, max]`, rounded to 1e-5° and 0.01 °C, with an in-process LRU of 32 maps.
   - Measured on the stored Phoenix 4 km² map: **25 KiB vs 164 KiB** full JSON (6.5× smaller); 0.04 s from memory.
   - 64 km² maps are ≈360 KiB.
   - Real tiles are uniform ≈100 × 100 m (0.00108° × 0.00089°), so bounding boxes are exact to about 1 m.
3. `GET /api/geocode?q=`: **Nominatim** proxy (`app/integrations/geocoding.py`).
   - US only (`countrycodes=us`, re-checked against the US boxes), at most 1 request per second globally, 24 h cache, generic app User-Agent (no personal data), 30 requests per minute per IP.
   - Live check: "Tempe, Arizona" → Tempe (33.386, -111.926).
4. `GET /api/showcase`: curated areas with cache status (`app/data/showcase.py`).
5. `include_result=false` on job and heatmap responses, plus an always-present `summary` (tile count and stats) and `cache_key`, keep responses light for the browser.
6. `scripts/generate_showcase.py`: generates showcase maps through the API and writes a statistics-only summary to `evaluation/api/results/phase3_showcase.json`.

**Showcase generation (live, 2026-12-16):**

| City (8 km square, 2025-07-15, day) | Result | Tiles | Daily average range | Daily maximum range | Credits |
|---|---|---|---|---|---|
| Phoenix, AZ | ✅ completed in 42 s | 6,281 | 36.65–37.09 °C | 40.02–40.36 °C | 4,220 |
| Las Vegas, NV | ✅ completed in 31 s | 6,226 | 36.34–37.85 °C | 41.01–41.52 °C | 4,220 |
| Houston, TX | ✅ completed in 32 s | 6,404 | 30.30–32.25 °C | 34.58–36.92 °C | 4,220 |
| Miami, FL | ❌ **HTTP 400:** "outside supported U.S. coverage" | — | — | — | 0 |
| New York, NY | ❌ **HTTP 400:** "outside supported U.S. coverage" | — | — | — | 0 |

- **12,660 credits spent**, exactly 3 × 4,220. The rejections were free, as documented.
- Miami and New York were removed from the showcase rather than shown broken.
- The remaining approved 8,440 credits were **not** spent on substitute cities without asking.
- Credits: **32,440 used, 967,560 remaining** (until 2027-01-14).

**Frontend** (`frontend/`):
- **Explorer** (`components/explorer.tsx`): a full-bleed map with a side panel on desktop, and the map on top with the panel below on mobile.
- **Controls:** place search (an ARIA combobox with keyboard support, debounced and abortable), "use my location" (permission and US checks), area size, date (2021 → today), and full day or a specific **local** hour.
- **Cost-honest action card:** a free dry run on every change. It shows "Saved map, free" (which auto-loads), "New map: uses 4,220 credits (today X of Y)" with a Generate button, live job progress, FortyGuard rejections shown verbatim, and budget refusals.
- **Map** (`components/heat-map.tsx`): MapLibre with the OpenFreeMap positron basemap. Tiles are a fill layer coloured by the selected metric, with a hover outline and readout (°F/°C), the dashed outline of a pending area, and fit-to-data.
- **Legend** with the real min/max/spread. **Summary panel** with coolest, average, warmest, spread and standard deviation, labelled "Measured", with tile count, area and source.
- A daily average / maximum / minimum switch for full-day maps.
- A **units toggle** (°F default, °C in brackets).
- A credits indicator; attribution for FortyGuard, OpenFreeMap, OpenMapTiles, OpenStreetMap and Nominatim; and the status page moved to `/status`.

**Problems found and fixed during verification:**
1. **MapLibre v6 worker failed to load under Turbopack** ("Worker failed to load"; blank map). MapLibre locates its worker next to its own module, which Turbopack renames into a chunk.
   - Fix: `scripts/copy-maplibre-worker.mjs` copies `maplibre-gl-worker.mjs` into `public/maplibre/` (run automatically by `predev`/`prebuild`; git-ignored and lint-ignored), and `setWorkerUrl()` points MapLibre at it.
2. **Map canvas only 300 px tall:** `maplibre-gl.css` sets the container to `position: relative`, overriding `absolute inset-0`. Fix: size the container explicitly (`h-full w-full`).
3. **Style request aborted in development:** React Strict Mode mounts the map twice, and the discarded instance's aborted style request took down the live one. Fix: ignore errors from removed instances, retry the style twice before showing an error, and use a neutral error message.
4. **Stale map shown for a new choice:** after searching Tempe, the Houston map and summary stayed visible. Fix: changing area or time clears the loaded map and shows the new area's outline (a saved map reloads automatically).
5. **Hairline seams between tiles:** fill anti-aliasing disabled for the tile layer.
6. **Next.js 16 Cache Components:** `new Date()` in a client component blocked prerendering. Fix: the date input moved into its own component inside `<Suspense>`, per the bundled Next docs.
7. **React Compiler lint rules** (`set-state-in-effect`, preserved memoization, immutability): effects now set state only in promise callbacks; request parameters change only in event handlers.
8. **ESLint scanned the copied minified worker** (1,111 problems): `public/maplibre/**` added to the ignores.

**Data observation (not altered):** the Houston map shows a sharp, straight east–west boundary across the middle of the area (lighter north, darker south), visible in all three metrics. It is in FortyGuard's data, plausibly a boundary in their underlying model grid. It was **not** smoothed or hidden. Phase 4 should quantify such discontinuities before presenting "hotspots", and possibly ask FortyGuard.

**Files created:**
- Backend: `app/services/{areas,tiles}.py`, `app/integrations/geocoding.py`, `app/data/{__init__,showcase}.py`, `app/api/places.py`, `scripts/generate_showcase.py`, `tests/test_phase3_backend.py`
- Frontend: `lib/{api,cn,geo,heat-scale,units}.ts`, `components/{explorer,heat-map,search-box,legend,summary-panel,date-field}.tsx`, `components/ui/{button,badge,segmented}.tsx`, `app/status/page.tsx`, `scripts/copy-maplibre-worker.mjs`, `vitest.config.mts`, `tests/lib.test.ts`
- `evaluation/api/results/phase3_showcase.json`

**Files modified:**
- Backend: `app/api/fortyguard.py`, `app/services/{jobs,credit_guard}.py`, `app/main.py`
- Frontend: `app/{globals.css,layout.tsx,page.tsx}`, `components/system-status.tsx` (new tokens), `package.json` (dependencies; `test`/`predev`/`prebuild` scripts), `eslint.config.mjs`, `.gitignore`
- `README.md`

**New dependencies:** `maplibre-gl` 6.22, `clsx`, `tailwind-merge`, `class-variance-authority`, `lucide-react`; dev: `vitest` 4.1.

**Expected-outcome check:**

| Expected | Result |
|---|---|
| Search or locate a US place, choose a date, see the real FortyGuard heatmap with legend, summary and provenance | ✅ Verified in headless Chrome (Houston, Phoenix via showcase; Tempe via search, up to the cost step) |
| Works on desktop and mobile | ✅ Screenshots at 1440×900 and 390×844 |
| Repeat views cost nothing | ✅ Saved maps load through the free dry run and compact tiles. Credits unchanged during all UI tests |

### Phase 4 — Analytics and Environmental Intelligence

**Status:** **Complete and approved (2026-12-16).** Approved before implementation: "yes approved, raise the daily cap to 84,400 and go ahead". Completion approved: "yes approved, go ahead with phase 5". Credits spent on live tests: **25,580** (approved ceiling ~30,000).

**Objectives:** turn the measured maps into useful analysis (hotspots, environment, change over time), with every number labelled **Measured** (FortyGuard tile temperatures), **Model-derived** (FortyGuard env_params), **Derived** (our own calculation from measured data) or **Unavailable**.

**Planned changes:**
1. **Hotspots and cool spots** (free; derived from cached tiles):
   - Tiles above the map's 90th percentile (below the 10th for cool spots) are grouped into connected clusters on the 100 m grid.
   - Clusters are ranked by size and by how much warmer they are than the area average. Each shows location, area, mean temperature and excess.
   - Shown on the map (outlines plus numbered markers) and in a ranked list; clicking one zooms to it.
2. **Data-quality check** (free): detect straight-line steps between adjacent tile rows/columns that are far larger than typical (e.g. the Houston east–west boundary). Clearly mark "possible data boundary" and warn when a hotspot touches one. Nothing is smoothed or hidden.
3. **Environmental conditions at a point** (FortyGuard `env_params`, **2,900 credits each**, cached):
   - For the area centre or a selected hotspot, on the map's date. The reference temperature is taken **automatically from that tile's measured daily maximum**, the method the official quickstart uses.
   - Shows hourly apparent temperature, relative humidity and wet-bulb temperature, the air-quality indices, precipitation, cloud cover and clear-sky solar irradiance.
   - **Heat index is shown only at the hottest hour, with its caveat:** FortyGuard applies one temperature to all hours.
   - Labelled model-derived, with a note that it resolves on a coarse (~km) grid. Null parameters show as "Unavailable".
   - Same cost-honest flow: a free check, then "uses 2,900 credits".
4. **Period analysis for the current area** (**4,220 credits each**, cached): one request covers up to 31 days.
   - Options: average temperature over the period; **hours above a threshold** (`exceedance`); **longest continuous run above it** (`persistence`); **hour of daily peak** (`time_of_measure`).
   - Each is shown as its own map layer with correct units ("hours") and a legend.
5. **Historical comparison** (derived): pick two saved maps of the same area on different dates and show the change in min/mean/max. Where the tile grids align, also show a per-tile difference layer with a diverging blue ↔ red scale and a neutral midpoint, per the dataviz rules.
6. **Charts:** Recharts, following the dataviz method. Never a dual axis: temperature and humidity get separate charts. Hover tooltips, accessible labels and a table view.
7. **Backend:**
   - `POST /api/heatmap/{cache_key}/environment` (point → automatic anchor, dry-run supported) and `GET /api/heatmap/{cache_key}/analysis` (hotspots, cool spots, discontinuities).
   - Period requests extend the area endpoint (`filter_type` 4 and `analytic_type`); the compact tile format already supports `value` layers.
8. **Tests:** backend unit tests for clustering, discontinuity detection, anchoring and validation; Vitest for the diverging scale and formatting; headless-Chrome walkthrough; live tests within budget.

**Live test budget (needs approval):** up to **~30,000 credits** (~3% of 967,560):
- about 3 env_params points (8,700);
- about 3 period layers on a showcase city (12,660);
- 1 extra-date map for a comparison, e.g. Phoenix 2024-07-15 (4,220);
- a little margin.

**Daily-cap issue:** today (UTC) 28,220 of the 42,200 cap is used, leaving 13,980. The full test budget does not fit today. Options: (a) raise `CREDIT_DAILY_CAP` for this demo (e.g. to 84,400 ≈ 20 heatmaps/day); or (b) keep the cap and split the live tests across UTC days.

**New dependency:** `recharts` (charts).

**Expected outcome:**
- For any saved map, users see ranked hotspots and cool spots, any data-quality warnings, and, on request, environmental conditions and period or historical analysis.
- Every value carries a clear Measured / Model-derived / Derived / Unavailable label.

#### Phase 4 — what was actually done (2026-12-16)

**Config:** `CREDIT_DAILY_CAP` raised from 42,200 to **84,400** (user decision).

**Backend** (`app/services/analysis.py`, `app/api/analytics.py`; all derived analytics are free):
1. **Topological tile grid.** FortyGuard's tiles sit on a grid very slightly rotated relative to lon/lat: offsets drift by about one tile over ~80 rows. Rounding against one origin wrongly merged 63 of 6,281 Phoenix tiles.
   - Fix: neighbours are found geometrically (centre offset 0.5–1.5 tiles along an axis, under 0.5 across), and (row, col) are assigned by walking those links.
   - Result: **0 collisions** on all three showcase maps (80×79, 81×79, 82×81 grids), in 100–240 ms.
2. **Hot and cool spots.** Tiles ≥ P90 or ≤ P10 form 4-connected clusters of at least 3 tiles. They are ranked by Σ(tile − area mean), i.e. size × difference. Each spot has centroid, bounds, area, mean, peak and tiles. Spots within 0.3 °C of the mean are **weak**; if every spot is weak the map is **low-contrast**.
   - The first contrast rule (P90 − P10 < 0.3) was **wrong**: a unit test showed it labelled a map with a strong 3 °C local hotspot as low-contrast. It was replaced by the spot-based rule.
3. **Data-boundary detection.** A grid line is flagged when its mean step is ≥ max(6 × the typical neighbour difference, 0.15) and ≥ 70% of tile pairs jump the same way. Adjacent flagged lines merge into one band, positioned from real tile centres. Spots touching a band are flagged.
4. **Endpoints:**
   - `GET /api/heatmap/{key}/analysis?field=` (LRU cached; Houston first 2.0 s, then 0.05 s).
   - `POST /api/heatmap/{key}/environment` (`?dry_run=true` is free): finds the tile containing the point and uses its **measured daily maximum** (or the hour value for hourly maps) as the env_params reference temperature, at the tile centre for the map's date, 24 h series.
   - `GET /api/heatmap/{key}/related`: other saved maps of the exact same area.
   - `GET /api/compare?a=&b=&field=`: summary change and per-tile differences.
5. `POST /api/heatmap/area` accepts **period analysis**: `filter_type` 4 (≤31 days) with `analytic_type` exceedance / persistence / time_of_measure / tcm, plus `threshold` (°C) and `direction`.
6. `scripts/phase4_live_test.py`: named live steps; statistics-only summary in `evaluation/api/results/phase4_live_tests.json`.

**Frontend:**
- **Analysis tabs** under the map summary: Summary · Hotspots · Conditions · Over time.
- **Hotspots** (`components/analysis/hotspots-panel.tsx`): explained method; ranked H1… and C1… cards with mean, difference, area and a boundary warning; low-contrast and data-boundary callouts. On the map: numbered markers, an outline of the selected spot's tiles, a dashed boundary line, and fly-to on selection.
- **Conditions** (`environment-panel.tsx`):
  - Location: the selected place (default) or a hot/cool spot. Free check, then "Uses 2,900 credits"; saved results load free.
  - Charts (Recharts, dataviz rules): feels-like and wet-bulb temperature (one unit, two series, legend), and relative humidity on a **separate** chart (no dual axis).
  - Facts: peak feels-like and its hour; **heat index only at that hour, with caveat**; precipitation total; cloud cover with a data-dependent unit note; clear-sky GHI/DNI/DHI. An air-quality table (mean and peak per index), the "Unavailable" list, and a toggleable hourly table.
- **Over time** (`over-time-panel.tsx`):
  - Period analysis form (dates ≤31 days; type; threshold in the display unit, converted to °C and shown; above/below) with a cost card. Saved analyses for the area are listed free.
  - **Compare with another date:** a summary table (other / this / change), a caveat that two dates are not a trend, and "Show difference map".
- **Layers** (`lib/layers.ts`): period and difference results are shown as layers in place of the base map. Each has its own legend (hours, UTC hour, or a diverging signed change), a provenance badge, a note and "Back to temperature map".
- **Provenance badges** (`components/provenance.tsx`): Measured / Model-derived / Derived / Unavailable.
- **Diverging scale** (`lib/heat-scale.ts`): `#1757ac #338ced #9dc8f7 #efefef #f4b0a9 #de5955 #9d2b2b`. The blue arm comes from the dataviz reference palette; the red arm was generated at matching OKLCH lightness. Checked: arms symmetric, monotonic towards the neutral midpoint.
- `lib/use-job.ts`: a shared start-and-poll hook.

**Live results (2026-12-16; approved credits):**

| Step | Result | Credits |
|---|---|---|
| env_params, Phoenix selected place (anchor 40.24 °C) | ✅ 10.4 s. `America/Phoenix`. Feels-like 28.9–42.5 °C (peak 13:00). RH 19–35%. Cloud 0–8. Air-quality idx 58–84. No null parameters | 2,900 |
| env_params, Houston hotspot H1 on daily max (anchor 36.77 °C) | ✅ 10.4 s. `America/Chicago`. Feels-like 30.5–39.2 °C (13:00). RH 63–93%. Cloud 0–5 | 2,900 |
| env_params, Las Vegas hotspot H1 on daily average (anchor 41.36 °C) | ✅ 10.1 s. `America/Los_Angeles`. Feels-like 28.1–42.2 °C (13:00). RH 9–27%. Air-quality idx up to **115** | 2,900 |
| Phoenix 8 km, July 2025, hours above 40 °C (`exceedance`) | ✅ 41.8 s. **110–149 h**, mean 138.8 h | 4,220 |
| Phoenix 8 km, July 2025, longest run above 40 °C (`persistence`) | ✅ 37.5 s. **10–11 h** | 4,220 |
| Phoenix 8 km, July 2025, temperatures (`tcm`, `filter_type` 4) | ✅ 56.8 s. Returns the same three fields as a day map, over the month: avg 36.0–36.6, min 23.8–25.4, max 42.5–42.9 °C | 4,220 |
| Phoenix 8 km, 2024-07-15 full day (for comparison) | ✅ 28.2 s. avg 35.35–36.64 °C | 4,220 |
| *Not ours:* a full-day Phoenix map (different area size) generated in the UI at 02:33:04 UTC during the run | Recorded in the ledger; explains why the first run spent 18,460 instead of 14,240 | (4,220) |

- **Credits:** 66,460 used, **933,540 remaining** (until 2027-01-14). Today (UTC) 62,240 of 84,400.
- **Ledger:** every completed task matches FortyGuard's report.

**Findings:**
1. **Same grid across dates.** Phoenix 2024-07-15 vs 2025-07-15 matched **6,281 of 6,281 tiles one-to-one**, so per-tile differences are exact.
   - Change 2024 → 2025: daily average **+0.90 °C** (per tile +0.23 to +1.54); daily maximum **−0.29 °C** (−0.51 to −0.02).
   - Two single days; the UI says this is not a trend.
2. **Houston transition band:** east–west at latitude 29.7546–29.7582 (5 tiles ≈ 0.5 km). Total **−0.97 °C** going north on the daily average and **−1.76 °C** on the daily maximum. 100% of 80 tile pairs per line step the same way; typical neighbour difference 0.01 °C. Hotspot H2 (max metric) and the main cool spot touch it and are flagged.
3. **Phoenix 8 km is low-contrast:** top spot only +0.08 °C, P90 − P10 = 0.14 °C. **Las Vegas** has real spots (+0.43 / +0.46 °C hot, −0.63 °C cool), with no boundaries.
4. **Period layers are spatially coarse:** the July exceedance map shows blocks of roughly 0.6–1 km despite 100 m tiles. That is FortyGuard's data, shown unaltered.
5. **Cloud cover:** Phoenix 0–8, Houston 0–5 and Las Vegas 0–2 are consistent with octas. The older San Jose sample had 100, so the UI note is data-dependent.
6. Hourly feels-like temperature peaked at **13:00 local** in all three cities.

**Problems found and fixed:**
- Grid collisions (topological indexing).
- The contrast rule (spot-based).
- Boundary bands not merged (merging).
- Boundary text said "+1.75 °F" for a *drop* (now states drop or rise and direction; unsigned typical difference).
- The "Model-derived" badge wrapping (`whitespace-nowrap`).
- The environment default point: the map centre (a different tile from the place the user chose) became "Selected place".
- `useJob` typing.
- Test isolation (module-level caches leaked between tests; `conftest.py` clears them).
- Test expectations that were stricter than correct behaviour (P10 clusters legitimately absorb adjacent low-noise tiles).

**Files created:**
- Backend: `app/services/analysis.py`, `app/api/analytics.py`, `scripts/phase4_live_test.py`, `tests/test_phase4_backend.py`, `tests/conftest.py`
- Frontend: `components/analysis/{hotspots-panel,environment-panel,over-time-panel}.tsx`, `components/provenance.tsx`, `lib/{layers,use-job}.ts`, `tests/phase4.test.ts`
- `evaluation/api/results/phase4_live_tests.json`

**Files modified:**
- Backend: `app/config.py` (daily cap), `app/services/{areas,jobs,tiles}.py`, `app/api/fortyguard.py` (`load_compact`), `app/main.py`, `tests/test_api.py`
- Frontend: `components/{explorer,heat-map,legend}.tsx`, `components/ui/badge.tsx`, `lib/{api,heat-scale,units}.ts`, `package.json` (recharts)
- `README.md`

**Expected-outcome check:**

| Expected | Result |
|---|---|
| Ranked hot/cool spots and data-quality warnings for any saved map | ✅ Houston (band flagged), Phoenix (low-contrast flagged), Las Vegas |
| Environmental conditions on request | ✅ 3 live points. Saved results reload free in the UI |
| Period and historical analysis | ✅ Exceedance, persistence, period tcm live; date comparison and difference map in the UI |
| Every value labelled Measured / Model-derived / Derived / Unavailable | ✅ Badges on every panel and layer; empty parameters listed as Unavailable |

### Phase 5 — MCP, AI Assistant and Reports

**Status:** **Approved 2026-12-16** ("yes approved, go ahead with phase 6"). Implemented and tested. One part is still **incomplete**: the assistant has **not yet answered a real question**, because the Qwen provider rejects every request with `Arrearage` ("Access denied, please make sure your account is in good standing", Alibaba Cloud Model Studio overdue payment). Everything around it is tested with a scripted model. **Credits spent: 12,660** (approved ceiling ~22,000).

Plan approved 2026-12-16: "yes approved, go ahead with phase 5", which covered merging PDF reports into Phase 5, up to ~22,000 credits, and the `reportlab` + `matplotlib` dependencies. The original plan is kept below the implementation record.

#### Implementation record

**What was built:**
1. **Assistant backend** (`app/services/assistant.py`, `POST /api/chat`):
   - A tool loop of at most 8 steps over 10 tools: `search_place`, `check_area`, `get_map_details`, `highlight_spot`, `get_conditions`, `compare_dates`, `list_saved_maps`, `get_credit_balance`, `propose_paid_action`, `create_report`.
   - **No tool spends credits.** Paid work comes back as a `confirm_paid` or `report_needs_data` action with the exact request and cost. It only runs when the user clicks, through the normal credit-guarded routes.
   - Future dates are refused in code ("FortyGuard does not provide forecasts").
   - Tool results are capped at 6,000 characters and treated as data. The UI context is reduced to a few validated fields before it reaches the model.
   - Unknown tools, bad JSON and tool errors are returned to the model as errors and never crash the chat.
   - Limits: 12 messages of at most 4,000 characters each, 20 requests per 10 minutes per IP. No conversation is stored on the server.
   - If Qwen fails, the user sees "The AI assistant is temporarily unavailable. Maps, analysis and reports still work." The provider's details go to the server log only.
2. **FortyGuard MCP client** (`app/integrations/fortyguard_mcp.py`): Streamable HTTP, JSON-RPC, initialises once, and parses both JSON and SSE replies. It is restricted to the free read-only tools `credit_balance` and `heatmap_read`; any other tool is refused in code. The assistant uses it for credit questions and falls back to the REST usage endpoint.
3. **Qwen client** (`app/integrations/qwen.py`): OpenAI-compatible `chat/completions` over HTTPX, server-side only.
4. **Reports** (`app/reports/`; `GET /api/reports/templates`, `POST /api/reports/prepare`, `POST /api/reports/generate`, `GET /api/reports/{id}.pdf`):
   - **Area Heat Overview:** map with hot/cool spot markers, measured statistics table, distribution histogram, ranked spots, data-quality notes, saved conditions, methodology.
   - **Heat Over Time:** target date plus 0–3 days before and after. Includes a daily table, a min/avg/max line chart, day maps on one shared colour scale, a per-tile change map, the same date in other saved years, and methodology. Future days are skipped with a note.
   - **Hotspot & Conditions Brief:** ranked spots, conditions at hot spot H1 and at the selected place (charts and table), and saved period analyses.
   - `prepare` is free. It lists what is saved, what is missing and the credit cost. `generate` returns 409 with the missing list rather than fetching anything.
   - Every section carries a Measured, Derived or Model-derived label.
   - PDFs are stored in `backend/outputs/reports/` (git-ignored). Downloads accept only a 32-character hex id.
   - Chart drawing and PDF layout run on one dedicated worker thread (D19).
5. **Frontend:**
   - **Chat panel** (`components/assistant/chat-panel.tsx`), opened with "Ask HeatVision" on the map:
     - Suggested questions, and formatted replies built without HTML (`lib/chat-format.ts`).
     - Hints showing which tools were used.
     - Map actions applied automatically: show a saved area, open a tab, highlight a spot.
     - Confirmation cards for paid steps (Confirm or Cancel, with the cost).
     - "Fetch data and build report" cards, and PDF download cards.
     - On mobile it opens as a bottom sheet.
   - **Reports tab** (`components/reports/reports-panel.tsx`):
     - Template picker, and days before/after for Heat Over Time.
     - A free readiness check listing the missing items and their cost.
     - An optional checkbox to also fetch conditions.
     - A single button that fetches the missing data (only after the click) and then builds the PDF, followed by a download card.
   - `lib/paid.ts` runs confirmed jobs one after another. It only allows `/api/heatmap/area` and `/api/heatmap/{key}/environment` and only links to `/api/reports/{id}.pdf`, so a model-proposed URL can never be called.

**Live results (2026-12-16):**

| Test | Result | Credits |
|---|---|---|
| Forecast test: Phoenix heatmap for 2026-12-18 (`scripts/forecast_test.py`) | ❌ as expected: HTTP 400 "`date_time.start_date` (2026-12-18) is in the future. Requests must be for a past or present date." → **forecasts are not available** from FortyGuard | 0 |
| MCP `credit_balance` (`phase5_live_test mcp-free`) | ✅ `available_credits: 933,540`, server "FortyGuard" 4.0.11 (matched the REST usage report) | 0 |
| Overview + Hotspot brief of the saved Phoenix map (`reports-free`) | ✅ 3 pages each (151 KB, 127 KB), 10–11 s each | 0 |
| **Heat Over Time, Phoenix 8 km, 12–15 July 2025** (`over-time-phoenix`) | ✅ `prepare` listed 3 missing days at 12,660. All 3 maps completed (44.0 s, 44.9 s, 32.9 s; 6,281 tiles each). PDF 2 pages, 134 KB, built in 14.9 s | **12,660** |
| Qwen chat (`/api/chat` and a 5-token direct call) | ❌ **HTTP 400 `Arrearage`** (overdue payment). `GET /models` still returns 200. Re-checked at the start of this session: still blocked | 0 |

- Daily means, Phoenix 8 km (area mean of daily average): 12 Jul 37.0 °C, 13 Jul 37.2 °C, 14 Jul 37.0 °C, 15 Jul 37.0 °C. The per-tile change from 12 to 15 July is −0.08 to +0.03 °C (6,281 tiles matched). 2024-07-15 → 2025-07-15: +1.62 °F on the area mean.
- **Credits:** 933,540 → **920,880** remaining; FortyGuard's report shows exactly 12,660 spent. Today (UTC) 74,900 of 84,400.

**Problems found and fixed in this session:**
- Raw provider errors (billing URL, "Access denied") were shown in the chat. They now show a neutral message, and the details are logged on the server.
- PDF rendering (0.9–15 s per report) ran on the server's event loop, so other requests would have waited until it finished. It now runs on a dedicated thread; `/health` answered in 2.5 ms during a report.
- The line-chart legend covered the "Daily maximum" line, so it moved above the plot.
- The change-map colour bar repeated labels (+0.1, +0.1, +0.1…) on small ranges. Decimals now adapt to the range (±0.144 → `+0.108`, `+0.072`, …), and a unit test was added.

**Files created:**
- Backend: `app/api/{chat,reports}.py`, `app/integrations/{fortyguard_mcp,qwen}.py`, `app/reports/{__init__,charts,pdf,service}.py`, `app/services/{assistant,environment}.py`, `scripts/{mcp_discover,forecast_test,phase5_live_test}.py`, `tests/test_phase5_backend.py`
- Frontend: `components/assistant/chat-panel.tsx`, `components/reports/reports-panel.tsx`, `lib/{paid,chat-format}.ts`, `tests/phase5.test.ts`
- `evaluation/api/results/{phase5_forecast_test,phase5_live_tests}.json`, `evaluation/mcp/fortyguard_mcp_tools.json`

**Files modified:**
- Backend: `app/main.py` (wiring), `app/config.py` (`live_jobs_per_ip_per_hour` 5 → 12 so a 6-day report fits), `app/api/{fortyguard,analytics}.py` and `app/services/tiles.py` (shared compact cache and environment helpers moved to `services/environment.py`), `requirements.txt`
- Frontend: `components/explorer.tsx` (Reports tab, chat button and panel, UI actions), `lib/api.ts` (chat and report types)
- `README.md`

**Expected-outcome check:**

| Expected | Result |
|---|---|
| Ask in plain language; answers from real data | ⚠️ **Built and tested with a scripted model only.** Live answers are blocked by the Qwen account (Known Issue 34) |
| The assistant drives the map | ✅ `show_area` / `open_tab` / `select_spot` actions (unit-tested; UI wiring type-checked; not yet seen live) |
| Asks before spending credits | ✅ No assistant tool can spend. Tests confirm 0 FortyGuard calls when maps are proposed |
| Template reports with charts and tables | ✅ 3 templates, generated live from real data and reviewed page by page |
| "3 days before, 3 days upcoming" | ✅ Days before. Upcoming days: **not available**; FortyGuard rejects future dates (verified), and the report says so |
| MCP where it adds verified value | ✅ Free `credit_balance` live; paid tools blocked in code |

#### Original plan (approved 2026-12-16)

**User requirements (2026-12-16):**
- "make sure AI bot have full capabilities to identify the user need and do what he want".
- Let users **create reports from templates**: e.g. an area heatmap overview, and comparing an area's heat over time ("3 days before, 3 days upcoming"), handling similar questions.
- "make python files who can create docs who can create visual tables and charts".

**Proposed change to the phase order (needs approval):** merge **PDF reporting (old Phase 6) into Phase 5**, since the assistant creates reports. The old Phase 7 (Quality, Security, Deployment) becomes Phase 6.

**Objectives:**
- A grounded AI assistant (Qwen `qwen4-35b-a3b`, tool calling verified in Phase 1) that understands requests in plain language and **acts** using HeatVision's real capabilities.
- Template-based reports (PDF with charts and tables), generated by Python from saved data.
- FortyGuard MCP integrated where it adds verified value.

**Planned changes:**
1. **Assistant backend** (`POST /api/chat`): a server-side tool loop (at most ~8 tool calls per turn) with tools that wrap our existing services, so every answer comes from actual data:
   - `search_place`, `check_area` (free dry run), `get_map_summary`, `find_hotspots`, `get_conditions` (saved results only), `compare_dates`, `list_saved_maps`, `get_credit_balance`, `create_report`.
   - `propose_paid_action`: the model can **propose** a new map, conditions or period analysis, but cannot run it. The UI shows a confirmation card with the exact parameters and credit cost, and only the user's click runs it, through the existing credit guard. This follows FortyGuard's own MCP guidance.
   - Replies carry **UI actions** (show this map or layer, select this hotspot, open this report), so the chat drives the map.
2. **Grounding and safety:**
   - The system prompt allows answers only from tool results, citing map, date and provenance, and requires "not available" otherwise. No invented temperatures, forecasts or recommendations.
   - Tool outputs are treated as data (prompt-injection safe).
   - Limits: 20 messages per 10 minutes per IP, a maximum token budget, no conversation storage, and secrets never sent to the model.
3. **FortyGuard MCP client** (`app/integrations/fortyguard_mcp.py`, Streamable HTTP, verified above):
   - Used for **free read-only** tools: `credit_balance` (in chat answers) and `heatmap_read` (reading persisted FortyGuard statistics by activity id, to cross-check our cache).
   - Any paid MCP tool would go through the same confirmation and credit guard; none is planned by default.
   - MCP usage appears separately in FortyGuard's `credits_by_product.mcp`.
4. **Reports** (Python: `reportlab` for PDF layout and tables, `matplotlib` for charts and map images):
   - **Template A, Area Heat Overview:** cover; area map (heat tiles, hotspot markers, outline); measured stats table; temperature distribution chart; ranked hot and cool spots table; data-quality notes (boundaries, low contrast); saved environmental conditions if available (charts, air-quality table); methodology; provenance labels; attribution.
   - **Template B, Heat Over Time:** for an area and target date, the **N days before** (N = 1–3, user chosen), plus the same date in other years if saved. Each day is a separate FortyGuard map (4,220 credits per *missing* day). Contents: a daily min/avg/max line chart, a per-day table, small-multiple day maps, and a change-from-first-day map. **"Days after" only if a forecast source is verified (see test below); otherwise the report states that forecasts are unavailable.**
   - **Template C, Hotspot & Conditions Brief:** the top hotspots with locations; conditions at H1 versus the selected place (hourly charts, air quality); period layers (hours above threshold) if saved. Data only, no invented advice.
   - Flow: `POST /api/reports` checks which data is missing. Free if everything is saved; otherwise it returns the missing items and their cost for confirmation. Generated PDFs are stored on local disk (`backend/outputs/reports/`, git-ignored) and served by `GET /api/reports/{id}.pdf`.
   - Available as buttons in the panel and through the assistant.
5. **Frontend:**
   - A chat panel: messages, a simple formatted-text renderer, tool-progress hints ("Looking up Phoenix…"), confirmation cards for paid actions, map and report action buttons.
   - A **Reports** tab: template picker, parameters, cost and data check, generate, download.
6. **Tests:**
   - Backend: tool-loop tests with a mocked Qwen; grounding guards (a paid action is never executed by the model); report builders (PDF opens, pages and charts present); MCP client (mocked plus one live free call).
   - Frontend: Vitest for chat action handling.
   - Browser walkthrough of chat to map to report.

**Live test budget (needs approval): up to ~22,000 FortyGuard credits plus small Qwen token costs.**
- **Forecast test:** one heatmap for tomorrow's date on a showcase area. A rejection or failure is free; 4,220 only if FortyGuard actually returns future data.
- **Template B test:** Phoenix 2025-07-12, 13 and 14 day maps (3 × 4,220 = 12,660), to compare with the saved 2025-07-15.
- A margin for one assistant-triggered map, confirmed by me in the test (4,220).
- Free MCP calls (`credit_balance`, `heatmap_read`).

**New dependencies:**
- Backend: `reportlab` (PDF), `matplotlib` (charts/maps). Qwen is called with HTTPX (OpenAI-compatible); no SDK needed.
- Frontend: none planned (a small built-in formatter instead of a markdown library).

**Expected outcome:**
- Users can ask things like "How hot was downtown Houston on 15 July 2025, and where were the hotspots?" or "Make a report comparing Phoenix over the 3 days before 15 July 2025". The assistant answers from real data, drives the map, asks before spending credits, and produces downloadable PDF reports with charts and tables.

### Phase 6 — PDF Reporting (merged into Phase 5)

**Status:** Merged into Phase 5, as approved on 2026-12-16. PDF reporting is delivered there.

### Phase 6 (formerly Phase 7) — Quality, Security, and Deployment Preparation

**Status:** **Complete and approved (2026-12-16)**: "yes approved, restrict the raw-data routes". The raw-data restriction was implemented after that approval (see below). Plan approved: "yes approved, use recommended options and go ahead". The options chosen were host-neutral Docker images plus a guide, a CI workflow, and a local commit on a new branch with no push. The user also noted the assistant is still unavailable, so the live Qwen check was skipped. **Credits spent: 0.** HeatVision was **not deployed**.

#### Implementation record

**Security hardening (backend):**
- New `app/security.py`:
  - `client_ip()` trusts `X-Forwarded-For` only from `TRUSTED_PROXIES`, walking right to left so a spoofed left part is ignored. It is now used by every rate limiter (chat, reports, place search, paid jobs).
  - `SecurityHeadersMiddleware` adds `nosniff`, `no-referrer`, `DENY` framing and `Permissions-Policy` everywhere. In production it also adds `CSP default-src 'none'` and HSTS.
  - `BodySizeLimitMiddleware` returns 413 above 512 KB, both for a declared `Content-Length` and for streamed bodies.
- `app/main.py` and `app/config.py`:
  - `APP_ENV=production` turns off `/docs`, `/redoc` and `/openapi.json`.
  - `TrustedHostMiddleware` (`ALLOWED_HOSTS`).
  - A generic 500 handler (no internal details; logged on the server).
  - Report clean-up at startup and hourly (`REPORT_RETENTION_DAYS` 7, `REPORT_MAX_TOTAL_MB` 500).
- `/health/ready` is cached for 15 s, so the public endpoint cannot be used to hammer Supabase (three requests per check).
- `ReportService.compact()` refuses malformed map keys, so assistant-supplied keys never reach a database query.

**Security review findings (code read of every route, plus bandit rules):**
- ✅ Every paid path goes through the credit guard (daily cap, reserve floor, per-IP limit). No assistant tool can spend credits.
- ✅ Inputs are validated by Pydantic models (`extra="forbid"`, US bounds, date range, area and vertex caps) and route regexes. Report downloads accept only 32-hex ids. The browser calls only two allow-listed paid routes.
- ✅ Bandit rules (`ruff` `S`) found no issues in `app/`.
- Fixed: the limiters used the proxy's IP; the readiness check had no throttle; assistant map keys were not checked.
- ⚠️ **For the owner (Known Issue 41):** `POST /api/heatmap`, `GET /api/jobs/{id}` (full result by default) and `GET /api/heatmap/{key}/tiles` let anyone fetch FortyGuard-derived tile data directly. This is credit-guarded and needed by the map, but it is close to the "no public pass-through API" restriction in the terms. Should we restrict these routes before a public launch? Not changed without your decision.

**Security hardening (frontend):** `next.config.ts` sets:
- a Content-Security-Policy (self, the backend origin from `NEXT_PUBLIC_API_BASE_URL`, `tiles.openfreemap.org`; `'unsafe-eval'` in development only);
- `nosniff`, `strict-origin-when-cross-origin`, `DENY` framing;
- `Permissions-Policy: geolocation=(self)`, and HSTS in production;
- no `X-Powered-By`;
- `output: "standalone"` for the Docker image.

**Quality:**
- `ruff` added (config in `backend/ruff.toml`; rules E, W, F, B, S). It reported 77 findings, now 0:
  - Two `zip()` calls made `strict=True` (lengths must match) and three explicitly `strict=False`.
  - **`line_chart` silently dropped any series beyond 3** (it now raises an error).
  - A missing `raise … from`, and 2 unused imports.
  - Line length set to 130. The dense report layout and the already-run live-test scripts are exempt from some style rules (documented in `ruff.toml`).
- Accessibility:
  - The chat closes with **Escape** and returns focus to "Ask HeatVision".
  - Report template cards show a keyboard focus ring.
  - `Button` accepts `ref` (React 19 `ComponentProps`).
  - All 13 colour pairs in the new components pass WCAG AA (7 reach AAA; minimum 6.06:1).
- Error states:
  - Qwen down → neutral message.
  - Backend down → "HeatVision is temporarily unreachable. Please check your connection and try again in a moment." (replacing the developer wording "Is the backend running?").
  - Supabase down → 503 "Storage is unavailable" (tested).
  - FortyGuard refusal → shown as returned (Phase 3).

**Deployment preparation:**
- `backend/Dockerfile`: non-root uid 10001, one worker, `--no-proxy-headers`, health check, reports directory for a volume.
- `frontend/Dockerfile`: three stages, standalone, non-root, the API URL as a required build argument, health check.
- `.dockerignore`: `.env`, venvs, `node_modules`, outputs, evaluation and `.git` stay out of build contexts.
- `docker-compose.yml`: production-like local run on 127.0.0.1:3020/8020, secrets from `.env`, a named volume for reports.
- `.github/workflows/ci.yml`: backend lint, tests and pip-audit; frontend lint, types, tests, build and npm audit; image builds. Read-only permissions, no secrets.
- `DEPLOYMENT.md`: architecture, the single-instance rule, environment variables (server vs build time), migrations, build and run, operations, and the pre-launch checklist.
- `.env.example`: production settings documented; the `MCP` comment corrected.

**Git:** all work of Phases 1–6 was committed to the new local branch **`phases-1-6`** (106 files; `.env`, outputs, venvs and `node_modules` excluded by `.gitignore`). **Not pushed.** `main` is unchanged.

**Files created:** `backend/app/security.py`, `backend/ruff.toml`, `backend/Dockerfile`, `backend/tests/test_phase6_security.py`, `frontend/Dockerfile`, `.dockerignore`, `docker-compose.yml`, `.github/workflows/ci.yml`, `DEPLOYMENT.md`

**Files modified:**
- Backend: `app/{main,config}.py`, `app/api/{health,chat,reports,places,fortyguard}.py`, `app/reports/{service,charts}.py`, `app/services/assistant.py`, `app/integrations/fortyguard/{client,models}.py`, `requirements-dev.txt`, `tests/conftest.py`
- Frontend: `next.config.ts`, `components/{explorer,assistant/chat-panel,reports/reports-panel,ui/button}.tsx`, `lib/api.ts`
- `.env.example`, `README.md`

**Raw-data routes restricted (owner decision with the Phase 6 approval, 2026-12-16):**
- New setting `RAW_API_ENABLED` (default **off**). When it is off:
  - `POST /api/heatmap` (any polygon) and `POST /api/environment` (any point and temperature) **are not registered at all**. They return 404 even for invalid bodies, so their schema isn't revealed, and they are absent from the API schema.
  - Raw FortyGuard **heatmap** responses are **never returned** by `GET /api/jobs/{id}` or `POST /api/heatmap/area`, whatever `include_result` says. Only the summary (tile count and statistics) is returned.
  - The map keeps working through `GET /api/heatmap/{key}/tiles` (compact tiles), now limited to **60 requests per 10 minutes per IP** against bulk scraping.
- Still returned: environmental results (one point's 24 hourly values for the Conditions charts), derived analysis, comparisons and PDF reports.
- The frontend never used the raw routes. The unused `jobWithResult` helper was removed.
- `backend/scripts/phase2_live_test.py` uses the raw route. It now needs `RAW_API_ENABLED=true` in a local `.env` (development only).
- Tests: 4 new (raw routes absent with default settings, including for invalid bodies; raw heatmap withheld with the summary kept; tiles rate limit). The existing raw-route tests run with `raw_api_enabled=True`. One test moved to the public area route.
- Live on the dev backend: both raw routes 404 and absent from `/openapi.json`. The area route gives `result: None` with summary 6,281 tiles. Tiles 200 (373 KB). Saved conditions still return 24 hours.
- Browser (dev server): Phoenix Conditions charts loaded. The Over time period layer "Hours above 40 °C" (110–149 h) loaded.

**Expected-outcome check:**

| Expected | Result |
|---|---|
| Hardened backend and frontend | ✅ Verified in the running production containers (headers, docs off, host check, 413, non-root) |
| All checks green; no known vulnerabilities | ✅ 141 backend + 26 frontend tests, ruff, ESLint, tsc, build; pip-audit and npm audit report 0 known vulnerabilities |
| Docker images build and run locally | ✅ Both images healthy; full browser walkthrough on them with 0 CSP violations |
| CI ready | ✅ Workflow added. **Not yet run on GitHub** (it runs on your next push). Its steps were run locally, including tests without `.env` |
| Step-by-step deployment guide with checklist | ✅ `DEPLOYMENT.md` |
| Live assistant check | ⏸️ Skipped: Qwen still unavailable (user confirmed) |

#### Original plan (approved 2026-12-16)

**Pre-plan checks (free, read-only, 2026-12-16):**
- **Git history secret scan:** every value in `.env` was compared against `git log -p --all`. ✅ No secret is in history (only the non-secret model name matched). The single commit `91a576e` holds the Phase 1 skeleton and `.env.example` with empty values. A remote `v1` → `github.com/nngeek195/HeatVision-AI` exists.
- `npm audit --omit=dev`: ✅ 0 vulnerabilities.
- Gaps found:
  - no backend linter or Python dependency audit is installed;
  - no security headers (backend or frontend);
  - `/docs` is always on;
  - CORS origins and the client IP are not production-aware;
  - PDFs are never cleaned up;
  - no Dockerfiles or CI;
  - `.env.example` still describes `MCP` as a FortyGuard secret (it is a Supabase MCP command, Known Issue 13).

**Objectives:** make HeatVision safe and dependable to run publicly, and document exactly how to deploy it. **No deployment happens in this phase.**

**Planned changes:**
1. **Security review and hardening (backend):**
   - A full code review of every route for input validation, credit-spend paths, injection and data exposure.
   - Production settings (`APP_ENV=production`):
     - API docs off;
     - CORS origins from the environment;
     - trusted-host check;
     - generic 500 responses (no stack traces);
     - security headers (`X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`, `Permissions-Policy`);
     - a request body size limit.
   - **Real client IP behind a proxy:** `X-Forwarded-For` is trusted only from a configured proxy, so rate limits cannot be dodged by faking the header or applied to the proxy's IP for everyone.
   - **Report retention:** delete PDFs older than a configurable age (default 7 days) and cap total size, both at startup and periodically.
   - Re-check that every paid path goes through the credit guard (daily cap, reserve floor, per-IP limits).
2. **Security hardening (frontend):** response headers in `next.config.ts`, including a **Content-Security-Policy** limited to our backend, the OpenFreeMap tile/style hosts and the MapLibre worker, plus `Referrer-Policy` and frame blocking. Then re-scan the build output for secrets.
3. **Quality checks:**
   - Add `ruff` (backend lint) and fix its findings.
   - `pip-audit` and `npm audit` for known vulnerabilities.
   - Full test suites, type check and build.
   - Keyboard and screen-reader pass over the chat panel and Reports tab (focus, labels, `aria-live`), plus contrast of the new components.
   - Error states: backend down, Supabase down, Qwen down, FortyGuard refusal.
   - Re-check Known Issue 39 (blank map) in headless Chrome with GPU flags; I can't drive a normal desktop browser, so I'll ask you to confirm once there.
   - If Qwen access is restored: a short live assistant check (a few conversations; small token cost, no FortyGuard credits).
4. **Deployment preparation (documents and configuration only):**
   - `backend/Dockerfile` and `frontend/Dockerfile` (non-root, pinned base images), `.dockerignore`, and a `docker-compose.yml` for a production-like local run, verified by building and running it locally.
   - A **GitHub Actions CI** workflow (tests, lint, type check, build, audits) that uses no secrets and makes no live API calls. Added as a file only; it runs only when you push.
   - A deployment guide (new `DEPLOYMENT.md`, linked from the README) covering:
     - environment variables (server-only vs browser);
     - the Supabase migrations;
     - a single backend instance (the in-memory rate limiter and render thread assume one) and persistent storage for PDFs;
     - health checks, logs and credit monitoring;
     - backups and rotating keys;
     - a **pre-launch checklist**, including FortyGuard usage-terms confirmation for public access (Known Issue 11) and Qwen billing.
   - Fix the `.env.example` comments.
5. **Docs:** README Testing Record, Known Issues (resolve or re-state each), and the deployment section.

**Not planned (explain-only unless you want them):** Redis or a database-backed rate limiter (only needed for more than one backend instance); moving PDFs to Supabase Storage (needed only if the host has no persistent disk).

**New dependencies:** backend **dev-only** `ruff` (linter) and `pip-audit` (vulnerability audit). No runtime dependencies are added. Docker is already installed (29.3.0).

**Budget:** **0 FortyGuard credits.** Qwen: a few thousand tokens, only if access is restored.

**Decisions needed with the approval:**
1. **Hosting target**, which shapes the Dockerfiles and guide:
   - ★ (a) host-neutral Docker images plus a guide for a typical setup (e.g. frontend on Vercel, backend on Render, Railway or Fly);
   - (b) one specific provider you already use;
   - (c) a single VPS with docker-compose.
2. **CI workflow:** add `.github/workflows/ci.yml`? ★ Yes. It only runs when you push.
3. **Git:** about 60 files of work since the first commit are uncommitted. Should I commit Phases 1–5 on a new branch at the end of Phase 6 (no push)? Committing and pushing remain your call.

**Expected outcome:**
- A hardened backend and frontend.
- All checks green, with no known vulnerabilities (or each one explained).
- Docker images that build and run locally.
- CI ready, and a step-by-step deployment guide with a pre-launch checklist.
- HeatVision ready to deploy once you give a separate, explicit go-ahead.

---

## API Evaluation Findings

No API keys or secrets are recorded here. Sources: **[Q]** the official quickstart repo, **[D]** `docs-api.fortyguard.com`, **[R]** our own saved result, **[T]** the Terms of Service, **[P]** the pricing page.

### 1. Existing work in this repository (pre-Phase 0)

| Script | What it does | Evidence of a run |
|---|---|---|
| `scripts/check_fortyguard.py` | `POST /v1/system/fetch-api-key-usage` via the official client | **No saved output.** Plan tier and credit balance are unknown. |
| `scripts/test_heatmap.py` | Heatmap over the official Diridon (San Jose) parcel; `2024-07-15 14:00`, `filter_type=1`, `granularity=100` | ✅ `evaluation/api/results/first_heatmap.json` (has an `activity_id`, i.e. it completed) |
| `scripts/test_environmental.py` | env_params at 37.3304, -121.9000; `2024-07-15 12:00–15:00`, `filter_type=2`, `temperature=27.35815` (the heatmap mean) | ⚠️ **No `environmental_parameters.json` saved.** Either it was not run or it failed. Unknown. |

All three scripts import the **official client** from the nested quickstart (`sys.path` injection) and load `.env` from the project root. They use `requests` (synchronous) and are fit for manual probing, not for a server.

**Our saved heatmap result [R]:**
- Shape: `{activity_id, result: {map_data, stats_data}}`.
- `map_data` is a GeoJSON `FeatureCollection`. It has **2 tiles** for this tiny (~3 acre) parcel at 100 m.
- Tile properties: `tile_id`, `average_temperature`, `min_temperature`, `max_temperature`. For a single hour, all three are equal (27.4127).
- `stats_data` keys: `temperature_stats {minimum, maximum, mean, standard_deviation}`, `overall_temperature_distribution` (5 values), `normal_temperature_distribution {x_axis, y_axis}`, `temperature_frequency {x_axis, y_axis}`.
- Values: min 27.3036, max 27.4127, mean 27.358 (°C).
- Lesson: **parcel-sized AOIs give almost no spatial variation.** A useful map needs neighbourhood- or district-sized AOIs.

### 2. REST API: verified surface [Q][D]

- **Base URL:** `https://api.fortyguard.com`. A dev environment exists at `https://tos-enterprise-api.dev.app.fortyguard.com`.
- **Auth (REST):** header `api-key: <key>`.
- **Pattern:** all analysis endpoints are asynchronous. `POST` returns `data.activity_id`. Then poll `GET /v1/status/{activity_id}` until `Completed`/`Failed`. A 404 immediately after submission is normal, so retry.
- **Status / HTTP codes [D]:** `400` (invalid input, not charged), `404` (not visible yet), `429` (rate limit exceeded), `500` (server error).

| Endpoint | Purpose | Credits / request [D] | Plan |
|---|---|---|---|
| `POST /v1/heatmap` | Tile heatmap over a polygon AOI | **3,500** Basic/Startup · **4,220** Premium | All |
| `POST /v1/env_params` | Heat index, apparent temp, wet-bulb, RH, AQI, solar, etc. at a point | **2,110** Basic/Startup · **2,900** Premium | All (Basic: ≤3 parameters/request) |
| `POST /v1/satellite` | Land-cover segmentation | 14,400 | Premium |
| `POST /v1/streetview` | Street-level segmentation | 8,600 | Premium |
| `POST /v1/heat_intelligence` | FortyGuard-generated PDF report (max 2 analysis categories on Premium) | 8,600 | Premium |
| `POST /v1/routing` | Temperature-aware routing (≤200 km) | 3,500 | Premium |
| `/v1/monitors…` | Forecast-based monitors and alerts | 3,500 | Premium |
| `GET /v1/status/{id}` | Poll results | Not listed as charged | All |
| `POST /v1/system/fetch-api-key-usage`, `…-custom-usage` | Credit usage | Not listed as charged | All |

**Plans [D][P]:** Basic gives 1,000,000 credits/month and heatmaps ≤10 mi². Premium gives 5,000,000 credits/month and heatmaps ≤50 mi². Startup is a one-time 1,000,000 credits over 6 months, with Basic limits. **Failed tasks are free; credits are deducted only on `Completed`.** Unused credits do not roll over.

**What the credit costs mean for a public site.** On Basic, 1,000,000 ÷ 3,500 ≈ **285 heatmaps per month**, or about 9 per day. On Premium, ≈1,184 per month. **We cannot let each visitor trigger fresh API calls.** This is the single most important constraint on the architecture.

**Heatmap request details [Q][D]:**
- `polygon_aoi`: a GeoJSON FeatureCollection with a closed Polygon, coordinates `[lon, lat]`.
- `date_time`: `start_date` (YYYY-MM-DD), `filter_type`, and the fields that go with it. `start_time`/`end_time` use HH:MM, 24-hour.
  - `1` = single hour
  - `2` = range of hours (same day)
  - `3` = single day
  - `4` = range of days (≤31 days)
- `granularity`: 60, 80 or 100 m (default 100). The docs [D] also list **20 m**, which uses a separate high-resolution catalogue with partial coverage.
- `analytic_type`: `tcm` (temperature, °C; the default), `time_of_measure` (hour of peak), `exceedance` (hours past a threshold), `persistence` (longest run past a threshold).
  - `exceedance` and `persistence` require `threshold` (°C) and `direction` (`above`/`below`).
  - The analysis types return `properties.value` plus `stats_data {analytic_type, units, n_cells, min, max, mean}`, **not** temperature fields.
- With `filter_type=3`, tiles carry daily `min`/`max`/`average_temperature`. **No per-hour fields are returned.**
- Date coverage: the quickstart says 2021 to today. The docs say the default earliest validation date is 2019-01-01, but acceptance does not guarantee coverage. **Future dates are unsupported.**
- Coverage: **US only.**

**env_params response [Q]** (official cached sample):
- `metadata {timezone, timezone_offset_hours, time_range{start,end,interval,count}, timestamps[]}`.
- `locations[0] {lat, lon, elevation, temperature, parameters{…}, solar_irradiance{clear_sky{ghi,dni,dhi}, description}}`.
- Parameters are hourly arrays: `heat_index_celsius`, `apparent_temperature_celsius`, `wet_bulb_temperature_celsius`, `relative_humidity_percent`, `precipitation_mm`, `cloud_cover_octas`, `air_quality:idx`, `air_quality_pm2p5:idx`, `air_quality_pm10:idx`, `air_quality_no2:idx`, `air_quality_o3:idx`, `air_quality_so2:idx`, `aqi_us_co`, `methane_ppb`, `co2_ppm`.
- `methane_ppb` and `co2_ppm` were **`null`** in the sample.

**Important data-interpretation caveats (from the official quickstart) [Q]:**
1. env_params **requires a `temperature` input**, and FortyGuard applies that one value to every hour. As a result, `heat_index_celsius` behaves like a humidity-sensitivity curve, **not** a diurnal measurement. It peaks overnight, and artefacts such as 70 °C at 05:00 have been observed. It is only meaningful near the hot hour. `apparent_temperature_celsius` *does* follow the real diurnal cycle.
2. env_params resolves on a **coarse weather grid**. Parcels 1.36 km apart returned byte-identical arrays.
3. At parcel scale, peak-temperature spread is tiny (≈0.9 °C), while `exceedance`/`persistence` (hours above a threshold) separate sites far better.

### 3. FortyGuard MCP: verified from official docs [D]

- **Endpoint:** `https://tos-mcp.app.fortyguard.com/mcp`
- **Transport:** remote MCP over HTTP / Streamable HTTP.
- **Auth:** `Authorization: Bearer <FORTYGUARD_API_KEY>`. This is a *different header format* from REST, but the same key.
- **Documented catalogue (nine tools):** `env_params`, `heatmap`, `heatmap_read`, `report`, `report_read`, `satellite`, `streetview`, `temperature_routing`, `temperature_routing_read`.
  - `env_params`, `satellite` and `streetview` return results directly.
  - `heatmap`, `report` and `temperature_routing` are asynchronous submit tools. Each one's `*_read` tool fetches its result.
- Validated clients per the docs: OpenAI Codex CLI, Cursor, Claude Code.
- **Not yet verified:**
  - The exact input/output schema of each tool. We must call MCP `tools/list` to discover them; tool names must not be assumed beyond the documented list.
  - Whether MCP calls cost the same credits as REST. Assume yes until measured.
- A community project, `fortyguard-mcp`, exposes a different, 12-tool set. It is **not official** and will not be used.

### 4. Qwen AI model (Phase 0 notes; **verified live in Phase 1, see §6**)

- `.env` contains `QWEN_API_BASE` (an Alibaba Cloud Model Studio workspace endpoint in `ap-southeast-1`, path `/compatible-mode/v1`, i.e. OpenAI-compatible), `QWEN_API_KEY`, and `QWEN_MODEL_NAME=qwen4-35b-a3b`.
- Public sources show the model listed by third parties: Vercel AI Gateway (`alibaba/qwen4-35b-a3b`) and an Apidog guide that mentions OpenAI-compatible access, function calling, JSON output and streaming. **No official Alibaba page for this specific model was found during Phase 0.**
- **Availability, region/key match, tool-calling support and pricing must be verified with a live call in Phase 1.** That would be a `GET /models` request plus one minimal completion.

### 6. Phase 1 verification results (2026-12-15)

Source: `evaluation/api/results/phase1_verification.json` (sanitised; no keys).

**FortyGuard `POST /v1/system/fetch-api-key-usage`:** HTTP 200 in 2.66 s.
- **Plan: `Premium`, cycle type `One-Time`.**
  - Billing period: 2026-12-15 → **2027-01-14**. The credits reset or expire then.
  - Key status `active`, `valid: true`, expiry 2027-01-14.
- **Credits: 1,000,000 total, 4,220 used, 995,780 remaining.** All 4,220 came from one "Heatmap Generation", i.e. the pre-Phase 0 `test_heatmap.py` run. That confirms the documented Premium heatmap cost of 4,220.
- This means `test_environmental.py` never completed a task. Failed tasks are free.
- The usage call itself did not consume credits: the total stayed at 4,220.
- The response also splits usage by product: `credits_by_product: {api, mcp, unlabelled}`. MCP usage is therefore tracked separately, which will be useful in Phase 5.
- **Budget implication:** 995,780 credits ≈ **235 Premium heatmaps** (4,220 each) or ≈343 env_params calls (2,900 each), **total until 2027-01-14**, not per month. Caching and pre-generation are essential.

**Qwen (`QWEN_API_BASE`, OpenAI-compatible):**
- `GET /models` returned HTTP 200 with 107 models. **`qwen4-35b-a3b` is listed.** Related models available: `qwen3.5-35b-a3b`, `qwen3.6-35b-a3b`, `qwen4-max`.
- `POST /chat/completions` with one tool definition: HTTP 200 in 1.83 s, `model: qwen4-35b-a3b`.
  - `finish_reason: tool_calls`, calling `get_point_temperature({"point": "A"})`.
  - **Function calling works.**
  - Usage: 183 prompt + 28 completion tokens.

### 7. Phase 2 live results (2026-12-16)

Source: `evaluation/api/results/phase2_live_tests.json`, which holds statistics only. Full responses are stored in Supabase `api_results`; raw tile data is not committed to the repo, per Terms of Service §4/§10.

**Setup:** downtown Phoenix, AZ. AOI 2 × 2 km (4.00 km², bbox `-112.084765, 33.439356, -112.063235, 33.457444`). Date 2025-07-15, granularity 100 m, `tcm`.

| Step | Request | HTTP | Time | Tiles | Result (°C) | Credits |
|---|---|---|---|---|---|---|
| A | heatmap, `filter_type` 3 (day) | 202 → completed | 24 s | 420 | tile daily min mean 32.90 · average mean 36.99 · max mean 40.21 | 4,220 |
| B | heatmap, `filter_type` 1, `start_time` 03:00 | 202 → completed | 37 s | 420 | mean 33.60 (range 33.47–33.68) | 4,220 |
| C | heatmap, `filter_type` 1, `start_time` 15:00 | 202 → completed | 38 s | 420 | mean 39.87 (range 39.79–39.93) | 4,220 |
| D | repeat of A | **200, cached** | 0 s | 420 | identical to A | **0** |
| E | env_params at the centre, `filter_type` 3, temperature 40.207 (A's mean daily max) | 202 → completed | 7 s | — | 15 parameters × 24 hours | 2,900 |

**Credits:** 4,220 → 19,780 used (995,780 → **980,220 remaining**). `credits_by_product.api` = 19,780, `mcp` = 0. The costs confirm the documented Premium prices: heatmap 4,220 and env_params 2,900.

**Findings:**
1. **`start_time` is interpreted in the AOI's local time.** This resolves Known Issue 5.
   - At 03:00 the tiles read 33.6 °C, close to the daily minimum of 32.9. At 15:00 they read 39.9 °C, close to the daily maximum of 40.2.
   - Under UTC, 03:00 would be 20:00 local and 15:00 would be 08:00 local, so the order would flip.
   - env_params agrees: `metadata.timezone = "America/Phoenix"`, offset -7, timestamps `2025-07-15T00:00:00-07:00 … 23:00:00-07:00`.
   - (Single location and day; consistent with all evidence so far.)
2. **Response shapes match the quickstart.**
   - Every tcm response has tile properties `tile_id, average_temperature, min_temperature, max_temperature` and stats keys `temperature_stats, overall_temperature_distribution, normal_temperature_distribution, temperature_frequency`.
   - For a single hour, min = avg = max per tile. For a single day, they differ.
3. **Spatial variation inside a 4 km² downtown area is tiny.** The daily-average std across tiles is 0.026 °C, with a range of 0.12 °C. The single-hour ranges are 0.21 °C (03:00) and 0.14 °C (15:00). The quickstart saw 5.85 °C across a 104 km² city.
   - **Implication for Phase 3:** at the current 10 km² cap, maps will look nearly uniform.
   - **Cost is per request, not per area** (4,220 credits whether 1 km² or 129 km²), so larger areas are both more informative and better value. **Decision needed** (see below).
4. **Response size:** 164 KiB for 420 tiles (≈0.4 KiB per tile). A cached repeat took 0.73 s through our API.
   - Rough estimate at 100 m: 100 km² ≈ 10,000 tiles ≈ 4 MB. At 60 m the tile count is ~2.8× higher.
   - Large areas will need a lighter response format for the browser (Phase 3).
5. **Task duration:** 24–38 s per heatmap and 7 s for env_params, in line with the async design.
6. **env_params (Phoenix):**
   - All 15 default parameters were returned and **none were all-null**. In the San Jose sample, `methane_ppb` and `co2_ppm` were null.
   - Elevation 333 m. Clear-sky solar GHI 577.11, DNI 691.61, DHI 85.63 W/m².
   - `apparent_temperature_celsius` follows the day: minimum 28.9 at 05:00, maximum 42.5 at 13:00.
   - `heat_index_celsius` (anchored to 40.2 °C for every hour) ranges 40.2–45.8 and is 42.9 at 03:00, which confirms the quickstart's caveat that heat index is **not** a diurnal measurement. The artefact is milder here than in humid San Jose, because Phoenix relative humidity was 21–29%.

### 8. FortyGuard MCP: live discovery (2026-12-16)

Source: `backend/scripts/mcp_discover.py` (read-only `initialize` + `tools/list`; no tasks run) → `evaluation/mcp/fortyguard_mcp_tools.json`.

- `initialize`: HTTP 200, server **FortyGuard 4.0.11**, protocol `2025-06-18`, no session header. Auth: `Authorization: Bearer <FORTYGUARD_API_KEY>`, as documented.
- **11 tools live**, versus 9 in the docs:

| Tool | Cost (Premium, per tool description) | Notes |
|---|---|---|
| `credit_balance` | **free**, read-only | not in the docs' list |
| `heatmap` | 4,220 | `date_time` in **local wall time at the AOI**, ≤ 31 dates, history from 2021-01-01; extra `idempotency_key`, `notify_by_email`; `map_type` ignored |
| `heatmap_read` | not stated (read-only) | "bounded persisted statistics" of an existing heatmap (`activity_id` / `heatmap_id`) |
| `env_params` | 2,900 | "**Future dates are unsupported**"; temperature must be supplied, never invented |
| `report` / `report_read` | per heat-intelligence pricing | point temperature in **°F** |
| `satellite`, `streetview` | Premium endpoint prices | imagery segmentation |
| `temperature_routing` / `_read` | 3,500 | routing |
| `monitoring` | list operations free; **all others 3,500** | not in the docs' list. Operations include `create_monitor`, `trigger_forecast`, `list_alerts`, `get_alert_report`… Forecast checks only raise **threshold-breach alerts** on a monitored heatmap |

- Every paid tool's description tells the client to "show the user the exact parameters and expected credit cost, and ask for confirmation before submission".

**Forecast conclusion (from tool descriptions; not yet live-tested):**
- There is **no documented way to obtain an upcoming-days temperature series**. `env_params` rejects future dates.
- The only forecast feature is monitor alerts (3,500 credits per operation, breach events rather than values).
- Whether `heatmap` accepts a future date is undocumented. A one-off test is proposed in the Phase 5 plan (a rejected or failed task is free).

### 5. Usage terms [T][P]

- Allowed: using outputs in our own "reports, analyses, designs, presentations and products".
- **Not allowed:** redistributing outputs "in bulk or as a standalone dataset, data feed or API"; reselling or sublicensing access; systematically storing outputs to build a substitute dataset; bypassing rate limits or credit limits; using outputs to train models that compete with FortyGuard.
- Attribution: FortyGuard *asks* to be credited as "FortyGuard" when outputs are published. We will always show this attribution.
- The pricing page says to **confirm redistribution, derivative-data and customer-facing rights before launch.** Public display to anonymous visitors is not addressed explicitly.

**Design consequences:**
- HeatVision must **not expose raw bulk tile downloads or a public pass-through API.**
- Caching is limited to serving our own product. Downloads are limited to curated PDF reports.
- **Before any public launch (Phase 7), written confirmation from FortyGuard should be obtained.**

## Proposed Architecture

```
 Browser (Next.js, MapLibre, Recharts)
     │  HTTPS, JSON only — no secrets in the browser
     ▼
 FastAPI backend ───────────────────────────────────────────────┐
  ├─ Input validation (Pydantic): US bbox check, polygon area    │
  │    caps, closed rings, date ≤ today, allowed filter types    │
  ├─ Rate limiter (per IP) + global daily credit budget guard    │
  ├─ Result cache (SQLite → Postgres-ready):                     │
  │    key = hash(normalised AOI, date_time, granularity,        │
  │              analytic_type, threshold, direction)            │
  │    historical results are immutable → cache indefinitely    │
  ├─ Credit ledger: every live call recorded (endpoint, est.     │
  │    credits, status, activity_id); usage endpoint reconciled  │
  ├─ Async job runner: submit → poll /v1/status → store result   │
  │    (frontend polls our job id; never FortyGuard directly)    │
  ├─ Analytics: stats, hotspots, distributions from cached tiles │
  ├─ Integrations: FortyGuard REST (HTTPX async), FortyGuard MCP │
  │    (Phase 5), Qwen (OpenAI-compatible), geocoder             │
  ├─ Chat: Qwen with backend-defined tools that read our cache   │
  └─ PDF: ReportLab from cached data only                        │
                                                                 ▼
                                          FortyGuard API / MCP, Qwen
```

**Key ideas:**

1. **Budget-first data access.**
   - Visitors browse **pre-generated, cached heatmaps** for a curated set of US areas and dates.
   - New live generation is allowed only within a global daily credit budget and a per-IP limit.
   - When the budget is exhausted, the UI says so honestly instead of inventing data.
2. **Grid-snapped areas of interest.** A user's view is snapped to fixed-size cells (for example ~2–4 km² squares, always well under the 10 mi² Basic cap). Identical requests then hit the cache instead of spending credits.
3. **Our own job API.** The backend owns submit-and-poll, retries on 404/429 with backoff, and persists the `activity_id`, so a browser refresh never re-submits a paid task.
4. **Provenance on every number.** Each value is labelled **measured** (FortyGuard tile temperature), **derived** (our statistics or hotspot ranking), **model-derived** (FortyGuard env_params, with the caveats above) or **unavailable**. This feeds the UI, the chatbot and the PDF.
5. **Grounded chatbot.**
   - Qwen gets backend tools that read *already-cached* data, such as `get_area_stats`, `get_hotspots` and `get_env_params`.
   - It must cite which dataset each answer came from, and say "not available" otherwise.
   - **The LLM cannot directly trigger credit-spending calls.**
   - The FortyGuard MCP will be integrated in Phase 5 behind the same budget guard, as a server-side MCP client. Its tool schemas must be discovered first, and calls to it must not consume extra credits unexpectedly.
6. **No forecasts.** The public heatmap/env endpoints do not guarantee forecast coverage. The forecast-based Monitors are Premium, cost 3,500 credits per call, and are designed for alerting, not public browsing. **No forecast feature will be built** unless a verified source is approved.
7. **Celsius stored, °F/°C displayed.** We store the API's native °C and convert only for display, with a user toggle defaulting to °F for a US audience.

## Technical Decisions

| # | Decision (proposed) | Reason |
|---|---|---|
| D1 | Write our own **async HTTPX** FortyGuard client in the backend, porting the logic of the official `client.py`; keep the official repo as a read-only reference | The official client is synchronous `requests` with blocking `time.sleep` polling. That suits notebooks but would block a web server. The payload shapes, endpoints and polling semantics will be copied exactly from the official client, not invented. |
| D2 | Do **not** modify `evaluation/` or the existing `scripts/` | CLAUDE.md: do not silently overwrite working code. They remain useful references and manual probes. |
| D3 | ~~Persistent cache + credit ledger in **SQLite** first~~ **Superseded 2026-12-15 by D10 (Supabase).** Original proposal:, accessed through SQLAlchemy so we can move to PostgreSQL | Results are immutable JSON blobs; one file needs zero infrastructure. PostgreSQL 16 is installed locally if needed later. **PostGIS** is not justified yet: tile sets are small (hundreds to a few thousand polygons) and Shapely handles them in-process. |
| D4 | **No Redis** for now | The rate limiting and cache needs of a single backend instance are met in-process plus SQLite. We will revisit for multi-instance deployment. |
| D5 | Frontend talks only to our backend | Keeps the FortyGuard and Qwen keys server-side, and makes the budget guard impossible to bypass. |
| D6 | Grid-snapped AOIs + curated pre-generated areas | Credit economics (≈285 heatmaps/month on Basic). |
| D7 | Heat colour scale separate from brand colours | Map readability and accessibility. |
| D8 | Provenance labels (measured / derived / model-derived / unavailable) | CLAUDE.md: never invent data and clearly distinguish data types. Also needed because env_params heat index is anchored to one input temperature. |
| D9 | No public raw-data download or pass-through API | Terms of Service §4/§10 restrictions on redistribution. |
| D10 | **Supabase PostgreSQL**, accessed only by the backend; RLS on with no public policies | User decision (2026-12-15). Managed Postgres needs no local infrastructure. Backend-only access keeps the credit ledger and cache tamper-proof. |
| D11 | Backend reaches Supabase via the **Data API (HTTPS) with the secret key**, not a direct Postgres connection | Postgres ports are blocked on the development network; HTTPS works everywhere. This avoids an ORM and DB driver dependency. Trade-off: migrations are applied in the Supabase SQL Editor rather than by a script. |
| D12 | Dev ports **8010 / 3010** (configurable) | 8000 and 3000 are already used by another local project (`whatsme`). |
| D14 | Store raw FortyGuard responses in Supabase; commit only statistics summaries to the repo | Terms of Service §4/§10 forbid bulk redistribution; summaries are enough for the progress record. |
| D15 | Credit guard limits per **UTC day** with a reserve floor, and **fails closed** | The key holds a one-time allowance (≈232 heatmaps left), so an unverifiable balance must never lead to spending. |
| D16 | Budget enforced on **estimated** cost at reservation time, reconciled against FortyGuard's usage report | FortyGuard reports usage only after completion. Reserving up front prevents concurrent overspend. Reconciliation matched exactly in Phase 2. |
| D17 | The assistant can **propose** paid work but never run it; the browser runs confirmed items only on two allow-listed routes | FortyGuard's MCP guidance (show parameters and cost, ask first) and our credit rules. A prompt-injected model can at most show a confirmation card. |
| D18 | Merge PDF reporting into Phase 5; the old Phase 7 becomes Phase 6 | User approval 2026-12-16: the assistant creates reports, so they belong together. |
| D19 | Report charts and PDF layout run on **one** dedicated worker thread | Keeps the async server responsive, and matplotlib's pyplot is not thread-safe. One thread is enough at the current rate limits. |
| D20 | Provider error details stay in server logs | Billing or quota messages are not useful to the public and reveal account state. |
| D21 | One backend instance, one worker (documented and enforced in the image `CMD`) | In-memory rate limits and the single render thread are per process. Scaling out first needs a shared limiter. |
| D22 | `X-Forwarded-For` honoured only from configured proxies, read right to left; uvicorn's own proxy handling is off | Prevents IP spoofing to dodge limits, and stops everyone sharing the proxy's limit. |
| D23 | Strict CSP/HSTS on the API only in production | `/docs` (Swagger UI) needs scripts in development; production serves no HTML from the API. |
| D24 | Host-neutral Docker images + guide; CI without secrets | User choice (recommended option). Works on Vercel/Render/Railway/Fly or a VPS; CI can never spend credits. |
| D25 | Assistant uses Claude through the official `anthropic` SDK when `CLAUDE_API_KEY`/`ANTHROPIC_API_KEY` is set; otherwise Qwen | User request after the Qwen account was blocked. `ClaudeClient` keeps the same `chat()` interface, so the tool loop, its safety rules (no paid calls, no forecasts) and the tests are unchanged. Raw response blocks (including thinking) are replayed unchanged in the tool loop, as the Messages API requires. Default model `claude-opus-5-5`, effort `medium`, server-side refusal fallback on; no `temperature` (rejected by current Claude models). |
| D26 | Single-VPS hosting: Docker Compose + Caddy on one domain (owner request) | Nothing but Docker on the server. Caddy renews HTTPS certificates itself. With one origin, the CSP and CORS stay simple. `sslip.io` works when there is no domain. |
| D13 | Frontend calls the backend directly from the browser (CORS limited to the frontend origin); Next.js reads **no** root `.env` | Next.js only loads `.env*` from `frontend/`, so server secrets in the root `.env` can never be inlined into the browser bundle. Verified by scanning the build output. |

## Decisions Needed Before Phase 1

These need your input. **Recommended options are marked ★.**

1. **FortyGuard plan.** Which plan is the key on (Basic / Startup / Premium)? Satellite, street view, heat intelligence and routing are Premium-only. ★ Approve running `scripts/check_fortyguard.py` (usage endpoint, not listed as charged) at the start of Phase 1 to confirm.
2. **Monthly credit budget for the public site.** ★ For example, reserve ~70% for curated pre-generation and ~30% for on-demand requests, with a hard daily cap.
3. **Basemap tiles for MapLibre.** ★ OpenFreeMap (free, no key) · MapTiler (needs a key, free tier) · Protomaps self-hosted.
4. **Location search (geocoding).** ★ Nominatim through our backend with caching (free, max 1 request/second, attribution required) · US Census Geocoder (free, US addresses only) · a paid provider.
5. **Storage.** ~~★ SQLite first (D3) · PostgreSQL from day one.~~ **Resolved 2026-12-15: Supabase.**
6. **Curated launch areas.** Which US cities and dates should be pre-generated first? (The official samples cover San Jose, Manhattan and Chicago.)
7. **Temperature unit default.** ★ °F with °C shown alongside, plus a toggle.
8. **Legal.** Will you contact FortyGuard to confirm that public display to anonymous users is permitted (Terms of Service / pricing-page note)? Needed before Phase 7, not before Phase 1.

## Known Issues and Limitations

1. **No evidence that `test_environmental.py` succeeded.** No result file was saved, so env_params is unverified by *our* key. The official cached samples show the response shape.
2. ~~Plan tier and remaining credits are unknown.~~ **Resolved in Phase 1:** Premium, one-time, 995,780 credits left until 2027-01-14.
3. ~~Qwen model is unverified.~~ **Resolved in Phase 1:** listed, chat and tool calling work.
4. ~~MCP tool schemas are undiscovered.~~ **Resolved 2026-12-16:** 11 live tools discovered (`evaluation/mcp/fortyguard_mcp_tools.json`). MCP usage is reported separately as `credits_by_product.mcp`. Original note: Only the tool names are documented. It is also unknown whether MCP calls consume credits differently from REST.
5. ~~Timezone of `start_time` is unclear.~~ **Resolved 2026-12-16:** local time of the AOI (see API Findings §7). Original note: The docs say `time_of_measure` returns **UTC** hours at 60–100 m, but the AOI's local timezone at 20 m. Whether `start_time` is local time or UTC is not stated. Our test (`2024-07-15 14:00`) gave 27.3 °C, while the official daily `tcm` for the same parcel shows a daily max of 27.6 °C and a mean of 20.9 °C. That is consistent with either reading. **This must be verified in Phase 2 before any "hour of day" is shown to users.**
6. **Unit inconsistency in the official client.** A docstring in `client.py` says tcm tiles are "°F", but the quickstart README and the API docs say °C. Our values (~27) are consistent with °C. We will treat tiles as **°C**, per the API docs.
7. **Date range wording differs.** The quickstart says 2021–today; the docs say default validation starts 2019-01-01 but coverage is not guaranteed. We will expose only dates we have verified.
8. **Nested git repo.** **Resolved in Phase 1** by git-ignoring the folder (the recommended option). Original note: `evaluation/api/temperature-api-quickstart/` contains its own `.git` directory. If the parent repo runs `git add evaluation/`, it will be recorded as an embedded repo (gitlink), not as files. **Decision needed:** add it as a proper git submodule, ignore it, or delete its `.git`. ★ Recommend adding it to `.gitignore` and documenting the upstream URL, since it is reference material.
9. ~~`backend/.venv` exists but has no web framework.~~ **Resolved in Phase 1** (dependencies now declared in `backend/requirements*.txt`). Original note: It contains httpx, pydantic, requests and python-dotenv only. FastAPI, uvicorn and pytest are not installed. It will be rebuilt from a declared dependency file in Phase 1.
10. **No git commits yet.** All files are untracked. Nothing has been committed. A first commit is a user decision.
11. **Public-use rights not yet confirmed** with FortyGuard (see Usage terms).
12. ~~`.env` naming risk.~~ **Resolved in Phase 1** (renamed to `SUPABASE_DB_PASSWORD`). Original note: `NEXT_PUBLIC_SUPABASE_PASSWORD` uses the `NEXT_PUBLIC_` prefix, which Next.js bundles into browser code. It is not exposed yet, because no frontend exists. It will be renamed in Phase 1.
13. ~~`.env` contains an `MCP` variable that holds a long secret-like value.~~ **Corrected 2026-12-16:** it is a Claude Code setup command for the **Supabase** MCP server (`claude mcp add … https://mcp.supabase.com/mcp?project_ref=…`). It contains no secret and is unrelated to FortyGuard's MCP; the app does not use it.
14. ~~Supabase tables not yet created.~~ **Resolved 2026-12-16** (user added the secret key and ran the migration; the first attempt showed "tables not created yet" until the SQL was run). Original note: This needs the user to add `SUPABASE_SECRET_KEY` to `.env` and run `backend/migrations/001_init.sql` in the Supabase SQL Editor. Until then, `/health/ready` returns 503 with exactly that reason. The SQL itself was validated on a local PostgreSQL 16.
15. **PostgreSQL ports blocked on the development network.** See the Phase 1 deviation note. `SUPABASE_DB_PASSWORD` is currently unused by the app.
16. **FortyGuard credits are a one-time allowance** expiring 2027-01-14 (≈235 heatmaps). Credit guards are mandatory before any user-triggered generation (Phase 2).
17. **Minor:** pytest shows `StarletteDeprecationWarning` ("Using httpx with starlette.testclient is deprecated; install httpx2"). It is harmless for now; revisit when FastAPI/Starlette finalise the change.
18. **Minor:** `npm install` reported `ERESOLVE overriding peer dependency` warnings from the Next.js 16.5 template. Build, lint and type-check all pass.
24. **FortyGuard coverage is regional, not nationwide.** Miami and New York (8 km squares) were rejected as "outside supported U.S. coverage" (free). The UI shows such rejections verbatim. There is no published coverage map, so the UI cannot pre-check coverage.
25. **Houston data shows a straight east–west discontinuity** (see the Phase 3 data observation). Phase 4 analysis must account for this.
26. **`@mapbox/jsonlint-lines-primitives` requires Node ≥ 22** (`EBADENGINE` warning on Node 20.20). It is part of MapLibre's style tooling and unused at runtime; the build and the browser are unaffected.
27. **Dev-only debugging handle:** `window.__hvMap` is set when `NODE_ENV !== "production"`.
28. **Remaining approved but unspent showcase budget:** 8,440 credits (2 maps). The user did not choose substitutes; unspent.
29. **The per-IP rate limiter is in-memory.** It resets whenever the backend restarts (including every `--reload` in development). That is acceptable for the demo; production would need a shared store (e.g. Redis or the database). Observed in Phase 4: the second test batch was allowed because a code edit had restarted the server.
30. **`time_of_measure` (hour of peak) is implemented but not live-tested.** It is reported in **UTC** at 60–100 m (per the docs) and is labelled as such.
31. **Analysis thresholds are heuristics** (P90/P10, minimum 3 tiles, weak < 0.3 °C, boundary factor 6 × typical / ≥ 0.15 / ≥ 70% consistency). They are documented in the API response (`method`) and the UI, and calibrated on three cities only.
32. **env_params resolves on a coarse grid** (per the quickstart). Nearby hot and cool spots may return near-identical conditions; the UI says so.
33. **Basemap glyph warnings:** when navigating quickly, MapLibre can log "Unable to load glyph range … Noto Sans Italic" for non-Latin basemap labels (aborted requests) and renders them locally. Cosmetic and outside our code.
21. **Heatmaps of small areas look flat.** **Decided 2026-12-16:** cap raised to 100 km², plus a 12,000-tile guard. Original note: See API Findings §7 finding 3. The 10 km² cap could be raised (cost per request is the same; Premium allows ≤50 mi² ≈ 129 km²). The trade-off is a bigger response (~4 MB per 100 km² at 100 m).
22. **Credits remaining: 967,560** after Phase 3 (one-time, until 2027-01-14) ≈ 229 heatmaps. Was 980,220 after Phase 2.
23. **Network-error edge case:** if a submission reaches FortyGuard but the reply is lost (network error), we mark the reservation as failed, although FortyGuard might still run and charge the task. This is rare. Reconciling the ledger against `/api/credits` will reveal it.
20. **Supabase latency.** Each Data API request takes roughly 300–450 ms from the development machine; the readiness check makes three requests in sequence (~0.9–1.3 s total). The project's database is in AWS `eu-west-1`. This is fine for caching, because each cache lookup replaces a FortyGuard task that takes seconds to minutes. Phase 2 should avoid chatty per-tile database calls.
34. **Resolved 2026-12-16 by switching to Claude.** *Historical:* **The Qwen account is blocked (`Arrearage`, overdue payment).** Every `chat/completions` call returns HTTP 400, while `GET /models` still works. **Action for the user:** settle the balance in Alibaba Cloud Model Studio, or provide another key. Until then the chat shows "temporarily unavailable"; maps, analysis and reports are unaffected.
35. **Resolved 2026-12-16 (Claude): three live conversations passed (see Testing Record).** *Historical:* **The assistant has not been verified with the real model.** Prompt quality, tool choice and Qwen's tool-call format in multi-step loops have only been tested with a scripted model. A live check (a few conversations, small token cost) is needed once Qwen works.
36. **Report generation takes 10–15 s for 8 km Phoenix maps** (about 1–2.5 s for smaller ones). It runs off the event loop on one worker thread, so concurrent report requests queue. They are limited to 10 per 10 minutes per IP.
37. ~~Generated PDFs accumulate.~~ **Resolved in Phase 6:** age- and size-based clean-up at startup and hourly. The random 128-bit download ids remain. Original note: **Generated PDFs accumulate** in `backend/outputs/reports/`, with no automatic clean-up yet. Anyone with a report's random 128-bit id can download it. Retention and clean-up belong in Phase 6 (deployment).
38. **The chat and report rate limiters are in-memory**, the same caveat as Known Issue 29.
39. **(Not reproduced in Phase 6:** the production-container walkthrough generated a report with the map intact.) **Headless-browser observation:** in one walkthrough run the map canvas went blank after a report was generated. It was not reproduced in a dedicated re-run (no WebGL context loss; map intact with the Reports tab open). This is likely the software WebGL (SwiftShader) used in headless Chrome; to re-check in a real browser.
40. **Slow container network on the development machine.** `npm ci` inside `docker build` timed out after about 8 minutes (`ETIMEDOUT`); pip downloads crawled. DNS and HTTPS from containers work, and host-network builds take about 90 s. Workaround: `docker build --network host` (noted in `docker-compose.yml`). This is local to this network; the Dockerfiles are unaffected.
41. ~~Raw-data routes vs FortyGuard terms.~~ **Resolved 2026-12-16** (owner decision): raw routes are off by default and raw heatmap responses are withheld; tiles are rate-limited (see Phase 6). FortyGuard's written confirmation (Known Issue 11) is still needed. Original note: `POST /api/heatmap`, `GET /api/jobs/{id}` (full result) and `GET /api/heatmap/{key}/tiles` return FortyGuard tile data to anyone. They are credit- and rate-limited and needed for the map. Options include returning compact tiles only, dropping `include_result` for heatmaps, or disabling the raw polygon route in production.
42. **The frontend CSP allows inline scripts** (`'unsafe-inline'`), which Next.js needs for statically prerendered pages without nonces. Nonces would require dynamic rendering of every page; `object-src 'none'`, `base-uri` and `frame-ancestors` are locked down.
43. **The CI workflow has not run on GitHub yet** (it needs a push). Its steps pass locally.
44. The frontend Docker image was built before the "temporarily unreachable" wording change. Rebuild it before any use (the next build or CI picks it up automatically).
19. **Next.js 16 `AGENTS.md`.** `create-next-app` generated `frontend/AGENTS.md`, which warns that this Next.js version has breaking changes and that its bundled docs (`node_modules/next/dist/docs/`) should be read before writing code. The frontend code in Phase 1 followed those docs.

## Testing Record

| Date | Command / action | Result |
|---|---|---|
| 2026-12-15 | `git check-ignore -v .env backend/.venv` | ✅ Both ignored (`.gitignore:1` and `.gitignore:5`) |
| 2026-12-15 | Parse `evaluation/api/results/first_heatmap.json` with Python (`python3 -I`) | ✅ Valid JSON; has `activity_id`; 2 tiles; mean 27.358 °C (pre-existing result, created before Phase 0) |
| 2026-12-15 | Parse the official cached heatmap and env_params samples in `temperature-api-quickstart/data/` | ✅ Shapes recorded above (tcm 329 / 2,224 tiles; exceedance/persistence use `value`) |
| 2026-12-15 | WCAG contrast calculation for the candidate palette (Python) | ✅ All four pairs ≥ 9.33:1 (AAA) |
| 2026-12-15 | Tool versions | Python 3.12.3, Node 20.20.2, npm 10.8.2, Docker 29.3.0, PostgreSQL client 16.16, git 2.43.0; pnpm and redis-server not installed |
| — | Live FortyGuard / Qwen / MCP calls | **Not run in Phase 0** (no credits spent) |
| — | Unit / integration tests | None existed in Phase 0 (no application code) |
| 2026-12-15 (P1) | Supabase reachability: DNS + TCP to `db.<ref>.supabase.co:5432` | DNS AAAA ok, TCP connect ok |
| 2026-12-15 (P1) | `psql` login to direct host (IPv6), and to the `aws-0`/`aws-1-eu-west-1` session poolers, with sandbox on and off | ❌ **Timeout** on all. `openssl s_client -starttls postgres` also got no reply. HTTPS to the project returned 401 in 0.74 s (reachable). Conclusion: Postgres protocol blocked on this network. |
| 2026-12-15 (P1) | `python -m scripts.verify_services` | ✅ FortyGuard usage HTTP 200 (Premium, 995,780 credits left). ✅ Qwen `/models` 200 (model listed). ✅ chat 200 with a tool call. |
| 2026-12-15 (P1) | `001_init.sql` on a throwaway local PostgreSQL 16 cluster (roles `anon`, `authenticated`, `service_role` created to mirror Supabase), run twice | ✅ Both runs OK (idempotent). RLS = true on all 3 tables. `anon` SELECT = false. `service_role` INSERT = true. Default `status = pending`; an invalid status is rejected by the check constraint. |
| 2026-12-15 (P1) | `cd backend && .venv/bin/python -m pytest -q` | ✅ **11 passed**, 1 warning (deprecation, see Known Issue 17) |
| 2026-12-15 (P1) | `npm run lint` | ✅ No errors |
| 2026-12-15 (P1) | `next typegen && tsc --noEmit` | ✅ OK. The first attempt without typegen failed with `Cannot find name 'LayoutProps'`, which is fixed by generating types first and is now in the `typecheck` script. |
| 2026-12-15 (P1) | `npm run build` | ✅ Compiled; `/` prerendered as static |
| 2026-12-15 (P1) | Secret scan of `frontend/.next` (208 files) for the actual values of `FORTYGUARD_API_KEY`, `QWEN_API_KEY`, `SUPABASE_DB_PASSWORD`, `MCP` | ✅ None present |
| 2026-12-15 (P1) | `./scripts/dev.sh` on 8000/3000 (first attempt) | ❌ Port 8000 was already used by another project. dev.sh stopped itself. **Fixed:** ports 8010/3010 plus a busy-port check. |
| 2026-12-15 (P1) | `./scripts/dev.sh` on 8010/3010 + curl | ✅ `/health` 200. `/health/ready` **503 with `missing: [SUPABASE_SECRET_KEY]`** (expected until the user's setup step). CORS preflight returns `access-control-allow-origin: http://localhost:3010`. Frontend serves the HeatVision page. |
| 2026-12-15 (P1) | Headless Chrome screenshot of `http://localhost:3010` | ✅ Page renders. The browser fetched readiness across origins and showed "Backend API: Responding", "Configuration: Missing SUPABASE_SECRET_KEY", "Database: not configured". |
| 2026-12-15 (P1) | Stop dev.sh (SIGTERM), check processes and ports | ❌ First version left `next-server` running on 3010 (npm does not forward the signal). **Fixed** by giving each service its own process group (`setsid`) and killing the group. ✅ Re-test: no leftover processes; ports 8010 and 3010 free. |
| 2026-12-15 (P1) | `BACKEND_PORT=8000 ./scripts/dev.sh` | ✅ Refuses to start with a clear message, exit code 1 |
| 2026-12-16 (P1) | Data API with secret key, before the SQL was run | `PGRST205 Could not find the table 'public.api_results' in the schema cache` (×3); key accepted (OpenAPI root 200, no paths). Diagnosed as "migration not yet applied". |
| 2026-12-16 (P1) | User ran `001_init.sql` in the Supabase SQL Editor; status page reported by user | ✅ Backend API OK; Configuration OK; Database OK, "Connected · 1283.4 ms" |
| 2026-12-16 (P1) | `check_supabase()` called directly | ✅ `ok: true`, `missing_tables: []`, 886.7 ms |
| 2026-12-16 (VPS) | `docker-compose.vps.yml` run locally with `SITE_DOMAIN=localhost` (Caddy local certificate) | ✅ All 3 services up, backend and frontend healthy; `/health/ready` ready; home 200; HTTP→HTTPS 308; CSP + HSTS present; `/docs` 404; raw route 404; `/api/chat` answered via Claude through Caddy (3,294 tokens). Stack stopped afterwards |
| 2026-12-16 (Claude) | Direct `ClaudeClient` two-step tool call (`claude-opus-5-5`) | ✅ `tool_calls` → tool result → final text; 386 + 434 tokens |
| 2026-12-16 (Claude) | Live `/api/chat` on the dev backend: "What can you do?", "temperature in Phoenix tomorrow?", "heat map for downtown Phoenix on 2026-07-15" | ✅ Grounded capability answer (no tools); forecast refused, with saved maps listed (`search_place`, `list_saved_maps`); paid map only **proposed** (`confirm_paid` action, 4,220 credits shown, nothing spent). 3,758 / 12,564 / 14,595 tokens. **0 FortyGuard credits** |
| 2026-12-16 (Claude) | `pytest -q` (new `tests/test_claude_client.py`: message/tool translation, thinking replay, refusal, SDK errors, provider selection), `ruff`, `pip-audit` | ✅ **154 passed**; ruff clean; 0 known vulnerabilities |
| 2026-12-16 (P6+) | Qwen re-check at user request: `qwen4-35b-a3b`, `qwen-plus`, `qwen-turbo` (5-token calls) | ❌ `Arrearage` on both available models (`qwen-turbo` not offered on this endpoint). The block covers the whole Alibaba Cloud account, not the code. Fix: settle the Model Studio balance, or set `QWEN_API_BASE/KEY/MODEL_NAME` to another OpenAI-compatible provider with tool calling |
| 2026-12-16 (P6+) | Raw-data restriction: `pytest -q`, `ruff` | First version answered 422 (not 404) for invalid bodies on the raw routes, because body validation runs before the route → routes now registered only when enabled. ✅ **145 passed**; ruff clean |
| 2026-12-16 (P6+) | Live dev backend: raw routes, area result, tiles, saved conditions, OpenAPI | ✅ 404/404; `result: None` + summary; tiles 200; conditions 24 h; raw routes absent from schema |
| 2026-12-16 (P6+) | Headless Chrome (dev): Phoenix Conditions + Over time period layer | ✅ both load; 0 console errors. The canvas rendered blank in this headless run again (Known Issue 39); legend and data present |
| 2026-12-16 (P6) | Git history secret scan (every `.env` value vs `git log -p --all`) | ✅ No secret in history |
| 2026-12-16 (P6) | `pytest -q` (final) | ✅ **141 passed** (16 new: headers dev/prod, docs off, 413 declared + streamed, host check, hidden 500 details, 7 client-IP cases, report clean-up, readiness cache, malformed key). First run: 3 failures from the readiness cache leaking between tests → reset in `conftest.py`. Streamed-body test first returned 400 (FastAPI turns body-read errors into 400) → middleware now answers 413 itself |
| 2026-12-16 (P6) | `pytest -q` with `.env` moved aside (CI conditions) | ✅ 141 passed; `.env` restored |
| 2026-12-16 (P6) | `ruff check app tests scripts` | 77 findings → ✅ 0 (fixes listed in Phase 6) |
| 2026-12-16 (P6) | `pip-audit -r requirements.txt` and on the full venv; `npm audit --omit=dev` | ✅ No known vulnerabilities (all three) |
| 2026-12-16 (P6) | `npm test` / lint / typecheck / build (standalone) | ✅ 26 passed; 0 problems; 0 errors; build OK |
| 2026-12-16 (P6) | WCAG contrast of 13 new colour pairs | ✅ all ≥ 6.06:1 (AA); 7 AAA |
| 2026-12-16 (P6) | `docker compose build` | ❌ `npm ci` ETIMEDOUT (slow container network, Known Issue 40) → ✅ `docker build --network host` for both images (backend 493 MB, frontend 294 MB) |
| 2026-12-16 (P6) | `docker compose up` + curl | ✅ both healthy; `/health/ready` ready; API CSP + HSTS + nosniff + DENY; `/docs` 404; bad Host 400; 600 KB body 413; backend runs as uid 10001; frontend CSP and headers present |
| 2026-12-16 (P6) | Headless Chrome on the production containers: Houston → Reports → free PDF → chat → Escape | ✅ map rendered; PDF served as an attachment and stored on the volume; chat showed the neutral Qwen message; Escape closed the chat and focus returned; **0 CSP violations** (only OpenFreeMap style warnings and the expected 502) |
| 2026-12-16 (P6) | Backend container stopped, page reloaded | ✅ clear error shown (wording then made user-friendly) |
| 2026-12-16 (P6) | Secret scan of both images (14,615 files) and `frontend/.next` (1,733 files) | ✅ No secret values, no `.env` file |
| 2026-12-16 (P5) | `forecast_test.py`: heatmap for 2026-12-18 (approved) | ✅ Rejected free, HTTP 400 "start_date is in the future". No forecasts |
| 2026-12-16 (P5) | Qwen: 5-token `chat/completions` (previous session and again this session) | ❌ HTTP 400 `Arrearage` both times; `GET /models` 200 (107 models) |
| 2026-12-16 (P5) | `pytest -q` (final) | ✅ **125 passed** (21 new: reports prepare/generate/409/422/download, 3 real PDFs, assistant loop with scripted Qwen (grounded answer, proposal only, future-date refusal, report via current map, missing-data confirmation, unknown tool/bad JSON, step limit, context sanitising), chat validation/502/503, MCP init+SSE, MCP tool error, tick formatter) |
| 2026-12-16 (P5) | `npm test` / lint / typecheck / build | ✅ **26 passed** (8 new: reply formatter, endpoint allow-list, report-link guard, credit sum, polling/progress, failed job); 0 lint problems; 0 type errors; build OK |
| 2026-12-16 (P5) | `phase5_live_test mcp-free reports-free over-time-phoenix` | ✅ MCP balance 933,540; 3 Phoenix PDFs; 3 day maps completed; **12,660 credits**, matching FortyGuard's report |
| 2026-12-16 (P5) | `/health` during report rendering, before and after D19 | Before (not measured directly): rendering ran on the event loop for the whole report time (0.9 s and 2.4 s measured for two Houston-map reports), so other requests would wait. After: ✅ 200 in 2.5 ms while a report rendered |
| 2026-12-16 (P5) | PDF pages rendered to PNG (`pdftoppm`) and reviewed | ❌ Legend over data, repeated colour-bar ticks → fixed → ✅ re-rendered and checked |
| 2026-12-16 (P5) | Headless Chrome: Houston → Reports tab → free overview PDF → Heat Over Time shows 3 missing days / 12,660 (not clicked) → chat panel → suggested question; mobile 390 px | ✅ PDF link created and served; cost shown before any spend; chat showed the Qwen error (now replaced by the neutral message); 0 console errors. Paid buttons were not clicked in the browser |
| 2026-12-16 (P4) | Calibration on real showcase maps (free) | First grid version: 63 Phoenix tiles collided ❌ → topological grid: 0 collisions ✅. Houston band found (100% consistency); Phoenix low-contrast; Las Vegas no boundaries |
| 2026-12-16 (P4) | `pytest -q` (final) | ✅ **104 passed** (18 new). A test caught the flawed P90−P10 contrast rule (fixed); 3 failures from leaked module caches and over-strict expectations (fixed) |
| 2026-12-16 (P4) | Live, free: analysis, related, env dry run, invalid point, cross-area compare | ✅ as described in Phase 4; invalid requests → 422 with clear messages |
| 2026-12-16 (P4) | `python -m scripts.phase4_live_test env-phoenix env-houston-hot exceedance-phoenix persistence-phoenix phoenix-2024` | ✅ 4 completed; phoenix-2024 ❌ 429 rate limited (the 5th job in the hour came from a UI-generated map). Spent 18,460 = 14,240 ours + 4,220 UI map (ledger verified) |
| 2026-12-16 (P4) | `python -m scripts.phase4_live_test phoenix-2024 range-phoenix env-vegas-hot` | ✅ 3 completed, **11,340** credits |
| 2026-12-16 (P4) | Live, free: compare Phoenix 2024-07-15 → 2025-07-15 | ✅ 6,281/6,281 tiles matched; avg +0.90 °C, max −0.29 °C |
| 2026-12-16 (P4) | Diverging scale check (OKLCH) | ✅ arms symmetric in lightness; monotonic towards the neutral midpoint |
| 2026-12-16 (P4) | `npm test` / lint / typecheck / build | ✅ **18 passed** (7 new); 0 lint problems; 0 type errors; build OK (`/`, `/status` static) |
| 2026-12-16 (P4) | Headless Chrome: Houston Hotspots + H1; Phoenix low-contrast, Conditions (saved, free), Over time saved exceedance layer, compare 2024 + difference map; full-height Conditions panel | ✅ all flows render. Screenshots reviewed (spot outline, boundary line, charts, AQ table, hours legend, diverging legend). 0 app console errors; basemap glyph warnings only (Known Issue 33). No paid action clicked |
| 2026-12-16 (P3) | `pytest -q` (final) | ✅ **86 passed** (17 new: snapping, compact tiles, LRU, geocoder parse/cache/User-Agent/errors, dry run, area flow, tiles 404/422, showcase, geocode validation) |
| 2026-12-16 (P3) | Live, free: compact tiles for the stored Phoenix 4 km² map | ✅ 200, 25 KiB, 420 tiles, 0.73 s (0.04 s cached); tile size uniform 0.00108° × 0.00089° |
| 2026-12-16 (P3) | Live, free: `/api/geocode?q=Tempe, Arizona` | ✅ Tempe 33.386, -111.926 |
| 2026-12-16 (P3) | Live, free: dry run for Phoenix 8 km | ✅ `cached: false`, 4,220 estimated, 64.01 km², within the daily cap |
| 2026-12-16 (P3) | `python -m scripts.generate_showcase` (approved credits) | ✅ 3 completed (Phoenix, Las Vegas, Houston). ❌ 2 rejected (Miami, New York: HTTP 400 outside coverage, free). **12,660 credits** |
| 2026-12-16 (P3) | Ordinal/sequential check of the heat ramp (dataviz `validateOrdinal`, steps 300–700) | ✅ lightness monotone, adjacent ΔL ≥ 0.06, single hue (1° spread) |
| 2026-12-16 (P3) | WCAG contrast of 18 UI text pairs and 2 non-text elements (dataviz `contrast()`) | ✅ all pass; 12 text pairs AAA; minimum 5.55:1 |
| 2026-12-16 (P3) | `npm test` (Vitest) | ✅ **11 passed** (ramp monotonic and darker, clamping, flat-range safety, MapLibre expression, unit formatting, °F deltas, date formatting, US check, tile→GeoJSON, column stats) |
| 2026-12-16 (P3) | `npm run lint` / `npm run typecheck` | ✅ 0 problems / 0 errors. Several rounds were needed first: MapLibre named exports, React Compiler rules, and generated-file ignore (see Phase 3) |
| 2026-12-16 (P3) | `npm run build` | ✅ First attempt ❌ (`new Date()` during prerender) → fixed with Suspense. Final: compiled; `/` and `/status` static |
| 2026-12-16 (P3) | Headless Chrome via DevTools protocol (`/tmp` script): load, open Houston, switch metric, search "Tempe", select, mobile Phoenix | First runs ❌: blank map (worker failure, then 300 px canvas, then aborted style). After the fixes ✅: map loaded at zoom 12.3 with **6,568 heat features** and 22,677 basemap features, **no console errors**, screenshots reviewed. "Generate" was never clicked (0 credits) |
| 2026-12-16 (P2) | Live readiness before migration 002 | ✅ Correctly reported `missing_columns: api_jobs.request_payload does not exist` with a "schema out of date" message |
| 2026-12-16 (P2) | `pytest -q` (final) | ✅ **67 passed** (validation 30+, client 6, jobs 14, API 7, config/health 11), 1 deprecation warning |
| 2026-12-16 (P2) | Mutation check: disabled the dedupe check and the daily cap in code, ran `tests/test_jobs.py`, then restored | ✅ Exactly the 2 matching tests failed (`test_identical_in_flight…`, `test_daily_cap…`). After restoring: all pass |
| 2026-12-16 (P2) | `python -m scripts.import_existing_results` ×2 | ✅ Imported, then "already present / already recorded" |
| 2026-12-16 (P2) | Live `POST /api/heatmap` with the pre-Phase 0 request | ✅ 200, `cached: true`, 2 tiles, mean 27.358 °C, 0 credits |
| 2026-12-16 (P2) | Live `POST /api/heatmap` with start_date 2019-06-01 | ✅ 422, never sent to FortyGuard |
| 2026-12-16 (P2) | `/health/ready` after the user applied migration 002 | ✅ 200 ready |
| 2026-12-16 (P2) | `python -m scripts.phase2_live_test http://localhost:8010` (approved live test) | ✅ A/B/C/E completed, D cached. **15,560 credits** spent (estimate 15,560). See API Findings §7 |
| 2026-12-16 (P2) | Ledger vs FortyGuard usage | ✅ 5 completed ledger rows totalling **19,780** = FortyGuard `credits_used` 19,780. 4 jobs completed, 5 cached results, no errors |
| 2026-12-16 (P2) | Cached repeat of step A, size and timing | ✅ 200 cached, 164 KiB, 420 tiles, 0.73 s; credits unchanged |
| 2026-12-16 (P1) | **RLS check with the publishable (browser) key:** GET and POST on `api_results`, `api_jobs`, `credit_ledger` | ✅ All 6 requests refused: HTTP 401, Postgres `42501` (permission denied). The browser key cannot read or write the backend tables. |

## Development Rules

1. Develop one phase at a time.
2. Obtain explicit approval before each new phase.
3. Test completed work.
4. Update this README after every meaningful checkpoint.
5. Preserve previous development records.
6. Never expose credentials.
7. Never fabricate data or test results.
8. Do not deploy publicly without approval.

## Sources Consulted (Phase 0)

- Official quickstart: https://github.com/FortyGuard-Tech/temperature-api-quickstart (local clone at commit `f6de12d`, MIT License)
- FortyGuard API docs: https://docs-api.fortyguard.com (endpoint pages, Known Limitations, MCP Overview, Quickstart, Client Setup, Authentication, Tools, Troubleshooting)
- FortyGuard pricing: https://www.fortyguard.com/api-pricing
- FortyGuard Terms of Service: https://www.fortyguard.com/terms-of-service (effective 2026-10-01)
- Qwen model listings (third-party, not authoritative): https://vercel.com/ai-gateway/models/alibaba/qwen4-35b-a3b, https://apidog.com/blog/qwen-4-35b-a3b-api
- Alibaba Model Studio OpenAI compatibility: https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope

## Latest Checkpoint

**Date:** 2026-12-16 (single-VPS hosting prepared at the owner's request)

**Completed:**
- At the owner's request ("host this in my vps and give access to others"), added a single-VPS setup. It needs only Docker on the server.
- New files:
  - `docker-compose.vps.yml`: Caddy (automatic HTTPS) plus the backend and frontend, on one domain. `/api/*` and `/health*` go to the backend; everything else goes to the frontend. Only ports 80/443 are public. The backend trusts `X-Forwarded-For` only from Caddy's fixed IP. `RAW_API_ENABLED` is forced off.
  - `deploy/Caddyfile`.
  - `VPS_GUIDE.md`: step-by-step guide for beginners.
- **Security note:** commit `8392f8c` (pushed to the public GitHub repo) contains `test.py` with a real Alibaba Model Studio API key. The key must be revoked in Alibaba Cloud. `test.py` is removed from the working tree, but it is still in the Git history.

**Open:** FortyGuard written public-use confirmation (Known Issue 11) before sharing publicly. The owner runs the deployment on their VPS.

---

*Previous checkpoint (2026-12-16, AI assistant switched to Claude):*

**Completed:**
- At the user's request, the assistant now uses Claude (`claude-opus-5-5`) through the official `anthropic` SDK. Files:
  - new `backend/app/integrations/claude.py` and `backend/tests/test_claude_client.py`;
  - `app/config.py`: `CLAUDE_API_KEY`/`ANTHROPIC_API_KEY`, `CLAUDE_MODEL`, `CLAUDE_EFFORT`, and `ai_provider`;
  - `app/main.py`, `app/services/assistant.py`, `app/api/chat.py`;
  - `requirements.txt`, `.env.example`, `DEPLOYMENT.md`.
- Verified live: the tool loop works, the forecast question is refused, and paid work is only proposed. 154 backend tests pass. Known Issues 34 and 35 are resolved.

**Note:** in `.env`, `QWEN_API_BASE`/`QWEN_MODEL_NAME` still hold the Alibaba values. They are ignored while `CLAUDE_API_KEY` is set.

**Open:**
- FortyGuard written public-use confirmation (Known Issue 11).
- CI's first run on GitHub (Known Issue 43).
- Rebuild both Docker images (Known Issue 44; the backend now needs `anthropic`).
- Set a spend limit on the Anthropic key.

**Waiting for:** The user's review. **No deployment or push without explicit approval.**

---

*Previous checkpoint (2026-12-16, Phase 6 approved; raw-data routes restricted):*

**Completed:**
- Raw pass-through routes off by default, and raw heatmap responses withheld.
- Tiles rate-limited.
- 145 backend and 26 frontend tests pass. Committed on the local branch `phases-1-6` (not pushed).

**Open:**
- Qwen access (Known Issue 34).
- FortyGuard written public-use confirmation (Known Issue 11).
- CI's first run on GitHub (Known Issue 43).
- Rebuild the frontend image (Known Issue 44).

**Waiting for:** The user's review. **No deployment or push without explicit approval.**

---

*Previous checkpoint (2026-12-16, Phase 6 implemented):*

**Completed:**
- Backend and frontend security hardening.
- Lint and audit tooling, accessibility and error-state fixes.
- Docker images verified in a production-like run.
- CI workflow, `DEPLOYMENT.md`, `.env.example`.
- 141 backend and 26 frontend tests; 0 known vulnerabilities; 0 credits spent.

**Open:**
- Qwen access (Known Issue 34).
- FortyGuard public-use confirmation (Known Issue 11).
- A decision on the raw-data routes (Known Issue 41).
- CI's first run on GitHub (Known Issue 43).

**Waiting for:** The user's review of Phase 6. All planned phases are now implemented. **No deployment without explicit approval.**

---

*Previous checkpoint (2026-12-16, Phase 5 approved; Phase 6 planned):*

**Completed:**
- Phase 5 approval recorded.
- Pre-plan checks: no secrets in git history; `npm audit` clean; hardening gaps listed.
- Phase 6 plan written.

**Waiting for:** Explicit approval of the Phase 6 plan, with three decisions: hosting target, CI workflow, and whether to commit the work locally.

---

*Previous checkpoint (2026-12-16, Phase 5 implemented):*

**Completed:**
- Grounded assistant backend (10 tools, proposals only for paid work) and the MCP client (free tools only).
- Three PDF report templates with charts and tables, plus the chat panel and Reports tab in the UI.
- 125 backend and 26 frontend tests pass; lint, types and build are clean.
- Live: forecast test (rejected, free), MCP balance, and three real Phoenix reports. 12,660 credits spent (920,880 left).

**Incomplete:** live assistant answers. The Qwen account is blocked for overdue payment (Known Issue 34).

**Waiting for:**
1. The user to restore Qwen access (or provide another key), so I can run a short live assistant check (small token cost, no credits).
2. The user's review of Phase 5 and **explicit approval to start Phase 6** (Quality, Security and Deployment Preparation).

---

*Previous checkpoint (2026-12-16, Phase 4 approved; Phase 5 planned):*

**Completed:**
- Free MCP discovery: 11 live tools; forecasts only via paid monitor alerts; `env_params` rejects future dates.
- The `MCP` .env variable identified as a Supabase MCP command.

**Waiting for:** Explicit approval of the Phase 5 plan, including:
1. merging PDF reports into Phase 5;
2. up to ~22,000 credits for live tests, including the one-off forecast test;
3. the new dependencies `reportlab` and `matplotlib`.

---

*Previous checkpoint (2026-12-16, Phase 4 complete):*

**Completed:**
- Hot/cool spots, data-boundary detection, environmental conditions with charts, period analysis layers, date comparison with a difference map, and provenance labels everywhere.
- 25,580 credits spent on live tests.
- All checks pass: 104 backend tests, 18 frontend tests, lint, types, build, browser walkthrough.

**Waiting for:** The user's review of Phase 4 and **explicit approval to start Phase 5** (MCP and AI chatbot).

**Next action:** On approval, present the Phase 5 plan: discover the FortyGuard MCP tool schemas (`tools/list`), design the grounded Qwen chatbot with backend tools over saved data, and set the budget rules for any MCP calls.

---

*Previous checkpoint (2026-12-16, Phase 3 approved; Phase 4 planned):*

**Waiting for:** Explicit approval of the Phase 4 plan, including up to ~30,000 credits for live tests and a choice on the daily cap: (a) raise it to 84,400, or (b) keep it and split the tests across UTC days.

---

*Previous checkpoint (2026-12-16, Phase 3 complete):*

**Completed:**
- Design system and interactive map UI on real FortyGuard data: search, geolocation, grid-snapped areas, cost-honest generation, legend, summary, °F/°C, mobile layout.
- 3 showcase maps (12,660 credits). Miami and New York are outside FortyGuard coverage (free rejections).
- All checks pass: 86 backend tests, 11 frontend tests, lint, types, build, browser walkthrough.

**Waiting for:**
- The user's review of Phase 3 and **explicit approval to start Phase 4**.
- Optionally, a choice of up to 2 substitute showcase cities (8,440 approved credits remain).

**Next action:** On approval, present the Phase 4 plan (analytics: hotspots, environmental parameters, historical comparison; measured vs derived vs unavailable labelling).

---

*Previous checkpoint (2026-12-16, Phase 2 approved; Phase 3 planned):*

**Completed:** Phase 2 approved. Area cap raised to 100 km² with a 12,000-tile guard (69 tests pass). Phase 3 plan written.

**Waiting for:** Explicit approval of the Phase 3 plan, including up to **21,100 credits** for curated showcase maps.

---

*Previous checkpoint (2026-12-16, Phase 2 complete):*

**Completed:**
- The FortyGuard integration is live-tested: validation, async client, result cache, credit guard, job tracking.
- 15,560 credits were spent, exactly as estimated. The ledger reconciles with FortyGuard. The time zone is resolved as local time.

**Waiting for:**
- The user's review of Phase 2 and **explicit approval to start Phase 3**.
- A decision on the AOI size cap (Known Issue 21).

**Next action:** On approval, present the Phase 3 plan (design system, map UI, location search, geolocation, using verified backend data).

---

*Previous checkpoint (2026-12-16, Phase 2 in progress; migration 002 applied by user):*

---

*Previous checkpoint (2026-12-16, Phase 1 complete):*

**Completed:** The Supabase setup was finished by the user. Readiness is fully green, and an RLS check confirmed that the publishable key is denied on all backend tables.

**Waiting for:** The user's review of Phase 1 and **explicit approval to start Phase 2**.

**Next action:** On approval, present the Phase 2 plan (FortyGuard API integration: async client, result cache, credit guard, job tracking), then wait for approval again before implementing.

---

*Previous checkpoint (2026-12-15, Phase 1 implemented):*

**Completed:**
- Phase 1 foundation: backend, frontend, the `dev.sh` runner, `.env.example`, `.gitignore`, and the migration SQL (validated locally).
- Verification calls: FortyGuard Premium with 995,780 credits until 2027-01-14; Qwen `qwen4-35b-a3b` with tool calling.
- All automated checks pass (see Testing Record).

**Waiting for (user actions):**
1. Add `SUPABASE_SECRET_KEY` to `.env`.
2. Run `backend/migrations/001_init.sql` in the Supabase SQL Editor.
3. Review Phase 1 and approve Phase 2.

After steps 1–2, the readiness check and an RLS check with the publishable key will be re-run and recorded here.

**Next action:** On approval, present the Phase 2 plan (FortyGuard API integration: async client, cache, credit guard, job tracking).

---

*Previous checkpoint (2026-12-15, after Phase 0 approval):*

**Completed:** Phase 0 approved. Supabase chosen as the database. Detailed Phase 1 plan written (see Phase 1 section).

**Waiting for:** Explicit approval to implement Phase 1.

---

*Earlier checkpoint (2026-12-15, Phase 0):*

**Completed:** Phase 0: repository audit, review of official FortyGuard materials (REST, MCP, limits, credits, terms), review of earlier API tests, and the architecture proposal.

**Waiting for:** Your explicit approval of Phase 0, and answers to [Decisions Needed Before Phase 1](#decisions-needed-before-phase-1).

**Next action:** After approval, present the detailed Phase 1 plan (Project Foundation), then wait for approval again before implementing.
