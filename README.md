# HeatVision AI

A public urban temperature intelligence platform for exploring urban heat, environmental conditions, temperature hotspots, historical patterns, and AI-generated reports.

## Project Status

| Item | Status |
|---|---|
| Project | HeatVision AI |
| Development status | Initial evaluation and planning |
| Current phase | Phase 0 — Repository Audit |
| Current approval | Pending |
| Next phase | Phase 1 — Project Foundation |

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

## Technology Stack

To be finalized after Phase 0 architecture review.

## Repository Structure

To be documented and updated as the project develops.

## Development Progress

### Phase 0 — Repository Audit and Architecture

**Status:** Pending

**Objectives:**
- Inspect the current repository.
- Review official FortyGuard materials.
- Review existing API tests and outputs.
- Verify available integrations.
- Propose the technical architecture.

**Completed work:** Not yet recorded.

**Files changed:** Not yet recorded.

**Tests and results:** Not yet recorded.

**Findings and decisions:** Not yet recorded.

**Known issues:** Not yet recorded.

**Approval:** Pending.

---

### Phase 1 — Project Foundation

**Status:** Not started.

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

Record verified API behaviour, endpoint capabilities, request and response structures, usage limitations, and credit consumption here.

Do not include API keys or other secrets.

## Technical Decisions

Record important architectural and implementation decisions, including the reason for each decision.

## Known Issues and Limitations

Record unresolved bugs, missing capabilities, data coverage limitations, and other risks.

## Testing Record

Record actual commands, test dates, results, and any failures.

Never report an unexecuted test as successful.

## Development Rules

1. Develop one phase at a time.
2. Obtain explicit approval before each new phase.
3. Test completed work.
4. Update this README after every meaningful checkpoint.
5. Preserve previous development records.
6. Never expose credentials.
7. Never fabricate data or test results.
8. Do not deploy publicly without approval.

## Latest Checkpoint

**Date:** 2026-12-16

**Completed:**
- Phases 0–6 are complete. The AI assistant runs on Claude (`claude-opus-5-5`).
- Single-VPS hosting is set up (`docker-compose.vps.yml`, `deploy/Caddyfile`, `VPS_GUIDE.md`) and live at the owner's domain.
- **Daily credit cap removed** (owner request). `CREDIT_DAILY_CAP` is now optional and unset by default; set a number to re-enable it. The 100,000-credit reserve floor and the per-visitor hourly limit still apply. The frontend shows "no daily limit".
- Tests: 155 backend passed, ruff clean; 26 frontend passed; typecheck, lint and build OK.

**Known issue:** the hosted assistant shows "temporarily unavailable". The same Claude key works from the development machine, so the cause is the VPS environment (`.env` contents or outbound network). It is being checked through the backend log.

**Open:** FortyGuard written confirmation for public use; revoke the Alibaba key that was exposed in commit `8392f8c`.

The full phase-by-phase record (tests, API findings, decisions D1–D26, known issues) is in the Git history, in the README before commit `c253fe3`.
