"""FastAPI application entry point.

Run locally:  uvicorn app.main:app --reload --port 8010   (from backend/)
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import analytics, chat, fortyguard, health, places, reports
from app.config import Settings, get_settings
from app.integrations.fortyguard.client import FortyGuardClient
from app.integrations.fortyguard_mcp import FortyGuardMcp
from app.integrations.geocoding import Geocoder
from app.integrations.claude import ClaudeClient
from app.integrations.qwen import QwenClient
from app.reports.service import ReportService
from app.security import BodySizeLimitMiddleware, SecurityHeadersMiddleware
from app.services.assistant import Assistant
from app.services.credit_guard import CreditGuard
from app.services.jobs import JobService
from app.storage.supabase import SupabaseStore

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("heatvision")


def build_services(app: FastAPI, settings: Settings, http: httpx.AsyncClient) -> None:
    """Attach data services to app.state, or leave them unset if not configured."""
    app.state.geocoder = Geocoder(http)  # needs no credentials
    if settings.missing_required():
        log.warning("Data services disabled; missing settings: %s", settings.missing_required())
        return
    store = SupabaseStore(http, settings)
    client = FortyGuardClient(
        http, settings.fortyguard_api_key.get_secret_value(), settings.fortyguard_base_url
    )
    guard = CreditGuard(store, client, settings)
    jobs = JobService(store, client, guard, settings)
    reports = ReportService(jobs, guard, retention_days=settings.report_retention_days,
                            max_total_mb=settings.report_max_total_mb)
    app.state.credit_guard = guard
    app.state.jobs = jobs
    app.state.reports = reports
    mcp = FortyGuardMcp(http, settings.fortyguard_api_key.get_secret_value())
    if settings.ai_provider == "claude":
        model = ClaudeClient(settings.claude_api_key.get_secret_value(), settings.claude_model, settings.claude_effort)
    else:
        model = QwenClient(http, settings.qwen_api_base, settings.qwen_api_key.get_secret_value(),
                           settings.qwen_model_name)
    log.info("AI assistant provider: %s (%s)", settings.ai_provider, model.model)
    app.state.assistant = Assistant(model, app.state.geocoder, jobs, guard, reports, mcp)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0)) as http:
        build_services(app, settings, http)
        jobs: JobService | None = getattr(app.state, "jobs", None)
        if jobs is not None:
            try:
                await jobs.recover()
            except Exception:  # startup must not fail because of housekeeping
                log.exception("Startup recovery failed")
        housekeeping = asyncio.create_task(_report_housekeeping(app))
        yield
        housekeeping.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await housekeeping
        if jobs is not None:
            await jobs.shutdown()


async def _report_housekeeping(app: FastAPI, every_s: float = 3600) -> None:
    """Delete old generated PDFs at startup and then hourly."""
    while True:
        reports: ReportService | None = getattr(app.state, "reports", None)
        if reports is not None:
            try:
                removed = await asyncio.to_thread(reports.cleanup)
                if removed:
                    log.info("Report clean-up removed %d old report(s)", removed)
            except Exception:
                log.exception("Report clean-up failed")
        await asyncio.sleep(every_s)


def create_app() -> FastAPI:
    settings = get_settings()
    prod = settings.is_production
    app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan,
                  docs_url=None if prod else "/docs", redoc_url=None if prod else "/redoc",
                  openapi_url=None if prod else "/openapi.json")
    # Middleware runs outermost-last-added: size limit → headers → host check → CORS → routes.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)
    app.add_middleware(SecurityHeadersMiddleware, production=prod)
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_request_bytes)

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception) -> JSONResponse:
        # Never leak stack traces or internal messages; the details go to the server log.
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"error": "internal", "detail": "Internal server error."})

    app.state.raw_api_enabled = settings.raw_api_enabled
    app.include_router(health.router)
    app.include_router(fortyguard.router)
    if settings.raw_api_enabled:  # development scripts only; off in production (FortyGuard terms)
        app.include_router(fortyguard.raw_router)
    app.include_router(places.router)
    app.include_router(analytics.router)
    app.include_router(reports.router)
    app.include_router(chat.router)
    return app


app = create_app()
