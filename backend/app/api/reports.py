"""Report endpoints (Phase 5).

GET  /api/reports/templates      available templates
POST /api/reports/prepare        what a report needs, what is saved, what is missing + credit cost (free)
POST /api/reports/generate       build the PDF from saved data (409 + missing list if not ready)
GET  /api/reports/{id}.pdf       download a generated report
"""

from __future__ import annotations

import json
import re

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import FileResponse, JSONResponse

from app.security import client_ip
from app.reports.service import REPORT_DIR, TEMPLATES, ReportNotReady, ReportParams, ReportService
from app.services.rate_limit import RateLimited, SlidingWindowLimiter
from app.storage.supabase import SupabaseError

router = APIRouter(prefix="/api/reports", tags=["reports"])
_generate_limit = SlidingWindowLimiter(limit=10, window_s=600)  # PDF rendering is CPU-heavy
_ID_RE = re.compile(r"^[0-9a-f]{32}$")


def _service(request: Request) -> ReportService:
    svc = getattr(request.app.state, "reports", None)
    if svc is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Reports are not available (check /health/ready).")
    return svc


@router.get("/templates")
def templates():
    return TEMPLATES


@router.post("/prepare")
async def prepare(params: ReportParams, request: Request):
    try:
        return await _service(request).prepare(params)
    except SupabaseError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Storage is unavailable.") from exc


@router.post("/generate")
async def generate(params: ReportParams, request: Request):
    try:
        _generate_limit.check_and_record(client_ip(request))
    except RateLimited as exc:
        return JSONResponse(status_code=429, headers={"Retry-After": str(exc.retry_after_s)},
                            content={"error": "rate_limited", "detail": str(exc)})
    try:
        return await _service(request).generate(params)
    except ReportNotReady as exc:
        return JSONResponse(status_code=409, content={"error": "missing_data", "detail": "Some required data is not saved yet.",
                                                      "missing_required": exc.missing})
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    except SupabaseError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Storage is unavailable.") from exc


@router.get("/{report_id}.pdf")
def download(report_id: str):
    if not _ID_RE.match(report_id):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Invalid report id.")
    path = ReportService.path_for(report_id)
    if path is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Report not found.")
    meta_path = REPORT_DIR / f"{report_id}.json"
    title = json.loads(meta_path.read_text()).get("title", "HeatVision report") if meta_path.exists() else "HeatVision report"
    filename = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-")[:80] + ".pdf"
    return FileResponse(path, media_type="application/pdf", filename=filename)
