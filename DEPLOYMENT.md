# HeatVision AI — Deployment Guide

Prepared in Phase 6 (2026-12-16). **HeatVision has not been deployed.** A public deployment needs the
owner's explicit approval and the [pre-launch checklist](#7-pre-launch-checklist) completed.

## 1. What gets deployed

```
Browser ──HTTPS──► Frontend (Next.js, static pages + standalone server)
   │
   └─────HTTPS──► Backend (FastAPI, ONE instance) ──► FortyGuard REST + MCP (API key)
                                                  ├─► Claude (Anthropic API key) — or Qwen
                                                  ├─► Supabase Data API (secret key)
                                                  └─► Nominatim (place search, 1 req/s)
```

- **The browser only ever talks to the frontend and the backend.** All keys stay on the backend.
- **The backend must run as a single instance with one worker.** Per-IP rate limits and the report
  render thread live in memory. More instances would multiply the limits. To scale out, first move the
  rate limiter to a shared store such as Redis or the database (not built).
- **Generated PDFs** are written to `backend/outputs/reports/`. Mount a **persistent volume** there. They
  are deleted after `REPORT_RETENTION_DAYS` (default 7), and the oldest go first above
  `REPORT_MAX_TOTAL_MB` (default 500).

## 2. Recommended setup (host-neutral)

Both parts ship as Docker images (`backend/Dockerfile`, `frontend/Dockerfile`), which run on any
container host. A typical low-maintenance combination:

| Part | Typical host | Notes |
|---|---|---|
| Frontend | Vercel (builds Next.js natively) **or** any container host using `frontend/Dockerfile` | Set `NEXT_PUBLIC_API_BASE_URL` at **build** time. The security headers in `next.config.ts` apply on both. |
| Backend | Render, Railway or Fly.io (Docker), **or** a VPS with `docker compose` | One instance, a persistent disk on `/app/backend/outputs/reports`, health check `GET /health` |
| Database | Supabase (existing project) | Already in use. Run the migrations below |

A single VPS also works: adapt `docker-compose.yml` (replace localhost URLs, bind ports to a reverse
proxy such as Caddy or nginx that terminates HTTPS).

## 3. Environment variables

Backend (server-only; set in the host's secret store, **never** in the frontend):

| Variable | Required | Example / default | Purpose |
|---|---|---|---|
| `FORTYGUARD_API_KEY` | yes | — | Temperature data (REST + MCP) |
| `CLAUDE_API_KEY` (or `ANTHROPIC_API_KEY`) | yes* | `sk-ant-…` | AI assistant (Claude, Anthropic Messages API) |
| `CLAUDE_MODEL`, `CLAUDE_EFFORT` | no | `claude-opus-5-5`, `medium` | Claude model and effort level |
| `QWEN_API_BASE`, `QWEN_API_KEY`, `QWEN_MODEL_NAME` | *alternative | `qwen4-35b-a3b` | Used only when no Claude key is set |
| `NEXT_PUBLIC_SUPABASE_URL` | yes | `https://<ref>.supabase.co` | Supabase project URL (public value) |
| `SUPABASE_SECRET_KEY` | yes | `sb_secret_…` | Backend-only database access |
| `APP_ENV` | yes | `production` | Docs off; strict CSP + HSTS on API responses |
| `CORS_ORIGINS` | yes | `["https://heatvision.example.org"]` | Frontend origin(s), JSON list |
| `ALLOWED_HOSTS` | yes | `["api.heatvision.example.org"]` | Host-header allow-list |
| `TRUSTED_PROXIES` | yes behind a proxy | `["10.0.0.0/8"]` | Only these peers may set `X-Forwarded-For`. Use the proxy address range **your host documents**. If it is wrong, every visitor shares the proxy's rate limit (too strict), or visitors can fake their IP (too loose) |
| `CREDIT_DAILY_CAP` | optional | unset (no daily cap) | FortyGuard credits per UTC day. **Off by default** (owner decision 2026-12-16). Set a number to re-enable |
| `CREDIT_MIN_RESERVE` | recommended | `100000` | Never spend below this balance |
| `LIVE_JOBS_PER_IP_PER_HOUR` | optional | `12` | New paid jobs per visitor per hour |
| `REPORT_RETENTION_DAYS`, `REPORT_MAX_TOTAL_MB` | optional | `7`, `500` | PDF clean-up |
| `MAX_REQUEST_BYTES` | optional | `512000` | Request body limit (413 above it) |
| `RAW_API_ENABLED` | **must stay unset/false** | `false` | Raw FortyGuard pass-through routes and raw heatmap responses. Development scripts only; enabling it in public would breach FortyGuard's "no pass-through API" term |

Frontend (build time):

| Variable | Example | Note |
|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | `https://api.heatvision.example.org` | Compiled into the bundle **and** the Content-Security-Policy (`connect-src`). Rebuild if it changes |

Do **not** give the frontend any other variables from `.env`. `SUPABASE_DB_PASSWORD` and `MCP` are not
used by the app.

## 4. Database (Supabase)

Run these once, in order, in the Supabase **SQL Editor**. Both are safe to re-run:

1. `backend/migrations/001_init.sql`: tables, Row Level Security with no public policies.
2. `backend/migrations/002_job_payload.sql`: stores request payloads for job recovery.

Check: `GET /health/ready` returns `200 {"status": "ready"}`. Supabase's own backups cover the cache,
job history and credit ledger. Raw FortyGuard responses stay in Supabase and must not be republished
(see §7).

## 5. Build and run

```bash
# Production-like local run (ports 127.0.0.1:3020 / :8020; secrets from the root .env)
docker compose up --build

# Images for a host
docker build -f backend/Dockerfile -t heatvision-backend .
docker build -f frontend/Dockerfile --build-arg NEXT_PUBLIC_API_BASE_URL=https://api.heatvision.example.org \
  -t heatvision-frontend .
```

- The backend image runs as a non-root user (uid 10001). It starts `uvicorn` with **one worker** and
  `--no-proxy-headers`, because `TRUSTED_PROXIES` handles forwarded headers. It has a built-in health check.
- The frontend image runs the Next.js standalone server as a non-root user on port 3000.
- Base images use version tags (`python:3.12-slim-bookworm`, `node:20-alpine`). For fully reproducible
  builds, pin them by digest and rebuild regularly for security patches.

## 6. Operating it

| What | How |
|---|---|
| Liveness | `GET /health` (no external calls) |
| Readiness | `GET /health/ready` (config + Supabase; cached 15 s) |
| Credits | `GET /api/credits` and FortyGuard's usage report. The ledger matched FortyGuard exactly in every live test |
| Logs | Backend logs to stdout. Provider errors (e.g. AI billing) appear there, **not** in the browser |
| Abuse limits | Map tiles: 60 / 10 min / IP. Paid jobs: daily cap, reserve floor, per-IP hourly limit. Chat: 20 requests / 10 min / IP. Reports: 10 / 10 min / IP. Place search: 30 / min / IP. Body ≤ 512 KB |
| Key rotation | Replace a key in the host's secret store and restart the backend. Nothing is cached in the images |
| CI | `.github/workflows/ci.yml`: lint, tests, type check, build, dependency audits, image builds. No secrets |

## 7. Pre-launch checklist

- [ ] **FortyGuard usage terms:** written confirmation that a free public website may show FortyGuard
      data (Terms §4/§10 restrict redistribution; README Known Issue 11). HeatVision never offers raw data
      downloads, but maps, statistics and PDFs are derived displays.
- [x] **AI assistant working**: switched to Claude on 2026-12-16 and verified live (the Qwen account was
      blocked for overdue payment). Set a spend limit for the Anthropic key in the Claude Console.
- [ ] Credit policy agreed for the public: `CREDIT_DAILY_CAP`, `CREDIT_MIN_RESERVE` and
      `LIVE_JOBS_PER_IP_PER_HOUR`. The credits are a one-time allowance expiring 2027-01-14.
- [ ] `APP_ENV=production`, `CORS_ORIGINS`, `ALLOWED_HOSTS` and `TRUSTED_PROXIES` set for the real domains. `RAW_API_ENABLED` **not** set.
- [ ] HTTPS on both domains. Persistent disk mounted for reports.
- [ ] Supabase migrations applied; `/health/ready` is 200.
- [ ] Attribution visible: FortyGuard, OpenFreeMap / OpenMapTiles / OpenStreetMap, Nominatim. Nominatim's
      usage policy (≤ 1 request/s, identifying User-Agent) is respected by the backend's cache and limiter.
- [ ] CI green on the commit being deployed.
- [ ] Owner's **explicit approval** to go public.
