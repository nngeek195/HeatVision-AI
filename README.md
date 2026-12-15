# HeatVision AI

A public urban temperature intelligence platform for exploring urban heat, environmental conditions, temperature hotspots, historical patterns, and AI-generated reports.

## Project Status

| Item | Status |
|---|---|
| Project | HeatVision AI |
| Development status | Phase 1 implemented — one setup step needs the user (Supabase secret key + run SQL) |
| Current phase | Phase 1 — Project Foundation (**implemented and tested; Supabase tables pending user action**) |
| Current approval | Phase 0: approved 2026-12-15. Phase 1: approved 2026-12-15, **completion review pending** |
| Next phase | Phase 2 — FortyGuard API Integration (not started; needs approval) |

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
| UI components | shadcn/ui (Radix primitives), restyled with our tokens | Proposed |
| Map | MapLibre GL JS | Proposed |
| Charts | Recharts | Proposed |
| Backend | Python 3.12 + FastAPI 0.168 + Pydantic 2.14 + pydantic-settings + HTTPX 0.29 + Uvicorn | **In use** (Phase 1) |
| Storage | **Supabase (managed PostgreSQL)** for result cache, job tracking and credit ledger. The backend reaches it through the Supabase **Data API over HTTPS** with the secret key (see D11) | Decided by user 2026-12-15; **tables pending user action** |
| Spatial maths | Shapely (server-side, small tile sets) | Proposed |
| PDF | ReportLab | Proposed |
| AI model | Qwen (`qwen4-35b-a3b`) via OpenAI-compatible endpoint | **Verified 2026-12-15** (listed, chat + tool calling work) |
| Redis / PostGIS | Not proposed for now (not justified yet) | Deferred |

## Getting Started (run the demo)

Prerequisites: Python 3.10+, Node.js 20.9+ and npm. A filled-in `.env` at the project root (copy `.env.example`).

```bash
# one-time Supabase setup (see "Supabase setup" below), then:
./scripts/dev.sh
```

- Frontend: <http://localhost:3010>, a status page showing backend, configuration and database health.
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
| Frontend lint / types / build | `cd frontend && npm run lint && npm run typecheck && npm run build` |
| Re-verify FortyGuard plan and Qwen (makes live calls; the usage call is free, Qwen costs a few tokens) | `cd backend && .venv/bin/python -m scripts.verify_services` |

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

**Status:** Implemented and tested on 2026-12-15. Approved by the user before implementation ("yes go ahead with phase 1"). **Not yet fully complete:** the Supabase tables need two user actions, because the direct database connection is blocked on this network (see *Deviation from plan* below).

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
| `/health/ready` green for config and Supabase | ⏳ **Not yet.** It correctly reports `SUPABASE_SECRET_KEY` missing until the user adds the key and runs the SQL. |
| Backend tests pass | ✅ 11 passed |
| FortyGuard plan and Qwen availability recorded | ✅ See §6 |

### Phase 2 — FortyGuard API Integration

**Status:** Not started.

### Phase 3 — Frontend and Interactive Map

**Status:** Not started.

### Phase 4 — Analytics and Environmental Intelligence

**Status:** Not started.

### Phase 5 — MCP and AI Chatbot

**Status:** Not started.

### Phase 6 — PDF Reporting

**Status:** Not started.

### Phase 7 — Quality, Security, and Deployment Preparation

**Status:** Not started.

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
4. **MCP tool schemas are undiscovered.** Only the tool names are documented. It is also unknown whether MCP calls consume credits differently from REST.
5. **Timezone of `start_time` is unclear.** The docs say `time_of_measure` returns **UTC** hours at 60–100 m, but the AOI's local timezone at 20 m. Whether `start_time` is local time or UTC is not stated. Our test (`2024-07-15 14:00`) gave 27.3 °C, while the official daily `tcm` for the same parcel shows a daily max of 27.6 °C and a mean of 20.9 °C. That is consistent with either reading. **This must be verified in Phase 2 before any "hour of day" is shown to users.**
6. **Unit inconsistency in the official client.** A docstring in `client.py` says tcm tiles are "°F", but the quickstart README and the API docs say °C. Our values (~27) are consistent with °C. We will treat tiles as **°C**, per the API docs.
7. **Date range wording differs.** The quickstart says 2021–today; the docs say default validation starts 2019-01-01 but coverage is not guaranteed. We will expose only dates we have verified.
8. **Nested git repo.** **Resolved in Phase 1** by git-ignoring the folder (the recommended option). Original note: `evaluation/api/temperature-api-quickstart/` contains its own `.git` directory. If the parent repo runs `git add evaluation/`, it will be recorded as an embedded repo (gitlink), not as files. **Decision needed:** add it as a proper git submodule, ignore it, or delete its `.git`. ★ Recommend adding it to `.gitignore` and documenting the upstream URL, since it is reference material.
9. ~~`backend/.venv` exists but has no web framework.~~ **Resolved in Phase 1** (dependencies now declared in `backend/requirements*.txt`). Original note: It contains httpx, pydantic, requests and python-dotenv only. FastAPI, uvicorn and pytest are not installed. It will be rebuilt from a declared dependency file in Phase 1.
10. **No git commits yet.** All files are untracked. Nothing has been committed. A first commit is a user decision.
11. **Public-use rights not yet confirmed** with FortyGuard (see Usage terms).
12. ~~`.env` naming risk.~~ **Resolved in Phase 1** (renamed to `SUPABASE_DB_PASSWORD`). Original note: `NEXT_PUBLIC_SUPABASE_PASSWORD` uses the `NEXT_PUBLIC_` prefix, which Next.js bundles into browser code. It is not exposed yet, because no frontend exists. It will be renamed in Phase 1.
13. **`.env` contains an `MCP` variable** that holds a long secret-like value. It is treated as a secret, and its purpose will be confirmed in Phase 5.
14. **Supabase tables not yet created (open, Phase 1).** This needs the user to add `SUPABASE_SECRET_KEY` to `.env` and run `backend/migrations/001_init.sql` in the Supabase SQL Editor. Until then, `/health/ready` returns 503 with exactly that reason. The SQL itself was validated on a local PostgreSQL 16.
15. **PostgreSQL ports blocked on the development network.** See the Phase 1 deviation note. `SUPABASE_DB_PASSWORD` is currently unused by the app.
16. **FortyGuard credits are a one-time allowance** expiring 2027-01-14 (≈235 heatmaps). Credit guards are mandatory before any user-triggered generation (Phase 2).
17. **Minor:** pytest shows `StarletteDeprecationWarning` ("Using httpx with starlette.testclient is deprecated; install httpx2"). It is harmless for now; revisit when FastAPI/Starlette finalise the change.
18. **Minor:** `npm install` reported `ERESOLVE overriding peer dependency` warnings from the Next.js 16.5 template. Build, lint and type-check all pass.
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

**Date:** 2026-12-15 (Phase 1 implemented)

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
