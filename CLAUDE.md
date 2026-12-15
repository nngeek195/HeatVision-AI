# HeatVision AI — Claude Code Project Instructions

## 1. Your Role

Act as the lead software engineer, solution architect, and UI/UX designer for HeatVision AI.

Build a reliable, attractive, production-quality urban temperature intelligence platform.

Work carefully, explain important decisions in simple language, and keep the implementation maintainable.

## 2. Most Important Working Rule: Phase-by-Phase Development

You MUST develop this project in phases.

- Work on only one phase at a time.
- Before starting a phase, explain its objectives, planned changes, and expected outcome.
- Wait for my explicit approval before implementing that phase.
- After implementation, run appropriate tests and verify the results.
- Update README.md with all completed work, files changed, tests, results, issues, and decisions.
- Summarize what you completed and explain what comes next.
- STOP and wait for my approval before starting another phase.

Never assume approval. Do not start the next phase automatically.

## 3. Project Overview

Project name: HeatVision AI.

HeatVision AI is a free public urban temperature intelligence platform.

Its purpose is to help people explore urban temperatures, identify heat hotspots, understand environmental conditions, examine historical patterns, and generate useful reports.

Initially, focus on supported locations in the United States because FortyGuard's data coverage is currently US-focused.

No user registration or login is required for the initial version.

## 4. Main Features

The planned platform includes:

1. Location search and supported browser geolocation.
2. Interactive urban temperature heatmap.
3. Temperature details and statistical summaries.
4. Hotspot identification and comparison.
5. Historical temperature analysis where data is available.
6. Environmental parameters such as heat index, apparent temperature, humidity, and air quality where supported.
7. AI chatbot that answers questions using actual platform data.
8. Detailed downloadable PDF reports.
9. Responsive, polished desktop and mobile experience.

Weather forecasts must only be implemented if a verified data source provides them.

Never invent temperature readings, historical records, forecasts, or environmental measurements.

## 5. Required Integrations

### FortyGuard Temperature API
Use the official API documentation and the provided official quickstart repository.

Inspect existing examples and working scripts before implementing integrations.

Do not invent endpoint paths, request fields, response schemas, or authentication methods.

### FortyGuard Temperature MCP
Inspect the official MCP setup guide and discover the actual available tools and schemas.

Do not assume tool names or capabilities.

### AI Model
The intended model is Qwen4-35B-A3B through an API.

Verify the actual provider, model availability, API format, and capabilities before implementation.

Do not expose API credentials in frontend code.

## 6. Technology Choices

First inspect the existing repository and propose a suitable architecture.

Potential choices include:

- Frontend: Next.js, TypeScript, Tailwind CSS.
- UI: shadcn/ui or equivalent components.
- Maps: MapLibre GL.
- Charts: Recharts.
- Backend: Python FastAPI.
- Data validation: Pydantic.
- HTTP requests: HTTPX.
- Spatial database: PostgreSQL with PostGIS, if justified.
- Caching: Redis, if justified.
- PDF generation: ReportLab.

Do not install unnecessary dependencies or introduce infrastructure without explaining why it is needed.

## 7. Visual Design Requirements

The website must look premium, modern, polished, and highly attractive.

Use these two color combinations as the core visual direction:

- **Wine on Blush**
- **Slate on Mint**

Create a consistent design system with documented color tokens, typography, spacing, borders, and component styles.

The map and data visualizations must remain easy to read.

Use strong visual hierarchy, refined layouts, subtle interactions, excellent spacing, and responsive design.

Avoid generic-looking dashboards, excessive gradients, clutter, and inconsistent components.

Check color contrast and accessibility.

## 8. Security and Data Rules

- Never commit API keys, passwords, or credentials.
- Keep secrets in environment variables.
- Maintain an appropriate .env.example without real credentials.
- Add .env and other sensitive files to .gitignore.
- Keep private API credentials on the server.
- Validate user inputs.
- Apply suitable rate limits and caching.
- Monitor API credit consumption.
- Do not make expensive or repeated API calls unnecessarily.
- Check FortyGuard usage terms before enabling public data access or redistribution.

## 9. Documentation Is Mandatory

README.md is the official project progress record.

Update it after every meaningful checkpoint.

Record:

- Current project phase and status.
- What was completed.
- What files were created or modified.
- What commands were run.
- Tests performed and their actual results.
- API or MCP findings.
- Important technical decisions and reasons.
- Known problems and limitations.
- Remaining tasks.
- Approval status and the next proposed phase.

Never claim a test passed unless it was actually executed successfully.

Preserve previous progress. Do not erase useful historical notes.

If a phase is incomplete, clearly mark it as incomplete.

## 10. Development Phases

Follow this sequence unless a change is proposed and approved.

### Phase 0 — Repository Audit and Architecture
Inspect the project, official FortyGuard quickstart, existing scripts, test results, documentation, and available integrations.

Produce an architecture proposal and implementation plan.

No feature implementation.

Update README.md and STOP for approval.

### Phase 1 — Project Foundation
Set up the agreed frontend and backend structure, configuration, environment handling, basic health checks, and development instructions.

Test the foundation.

Update README.md and STOP for approval.

### Phase 2 — FortyGuard API Integration
Implement and test the required Temperature API integrations.

Reuse verified working examples where appropriate.

Record real request and response behaviour, errors, data limitations, and credit usage.

Update README.md and STOP for approval.

### Phase 3 — Frontend and Interactive Map
Build the visual design system and main responsive interface.

Implement location search, supported geolocation, and the temperature map using verified backend data.

Update README.md and STOP for approval.

### Phase 4 — Analytics and Environmental Intelligence
Implement supported temperature statistics, hotspots, environmental information, and historical analysis.

Clearly distinguish measured, derived, and unavailable data.

Update README.md and STOP for approval.

### Phase 5 — MCP and AI Chatbot
Integrate the verified FortyGuard MCP capabilities and Qwen API.

Ground answers in available data. Avoid fabricated answers.

Update README.md and STOP for approval.

### Phase 6 — PDF Reporting
Generate useful, detailed PDF reports based on actual platform data.

Test report content, formatting, and downloads.

Update README.md and STOP for approval.

### Phase 7 — Quality, Security, and Deployment Preparation
Run appropriate frontend, backend, integration, and security checks.

Fix identified problems and document deployment requirements.

Do not deploy publicly without explicit approval.

Update README.md and STOP for approval.

## 11. Code Quality

- Use clear, descriptive names.
- Keep modules focused.
- Avoid unnecessary duplication.
- Handle errors properly.
- Add tests for important behaviour.
- Do not leave fake data or unfinished placeholder features presented as real functionality.
- Do not silently overwrite existing working code.
- Explain significant dependencies and architectural decisions.

## 12. First Action

Start with Phase 0 only.

Inspect the current repository and official FortyGuard materials.

Review existing API tests and results before proposing new API requests.

Do not implement features or modify existing working code during the audit.

Update README.md with your findings and proposed architecture.

Then STOP and wait for my explicit approval.

**These instructions take priority over any request to rush through multiple phases.**