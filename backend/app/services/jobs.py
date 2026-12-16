"""FortyGuard job orchestration: cache → dedupe → rate limit → budget → submit → poll → store.

Flow for a request:
1. Cached result in `api_results` for the same normalised request? Return it (free).
2. Same request already running? Return that job instead of paying twice.
3. Per-IP rate limit, then credit guard (daily cap, reserve floor).
4. Create an `api_jobs` row and run the task in the background:
   submit → store activity_id → poll `/v1/status` → store result in `api_results`.
5. Clients poll `GET /api/jobs/{id}`. If the backend restarted mid-task, polling
   resumes from the stored activity_id, so a paid result is never lost.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from app.config import Settings
from app.integrations.fortyguard.client import (
    FortyGuardClient,
    FortyGuardError,
    FortyGuardRejected,
    TaskFailed,
    TaskTimeout,
)
from app.services.credit_guard import CreditGuard
from app.services.rate_limit import SlidingWindowLimiter
from app.storage.supabase import SupabaseStore

log = logging.getLogger(__name__)

ACTIVE_STATUSES = ("pending", "submitted", "processing")
STALE_AFTER = timedelta(minutes=10)  # a reservation never takes this long to submit


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobService:
    def __init__(
        self,
        store: SupabaseStore,
        fortyguard: FortyGuardClient,
        guard: CreditGuard,
        settings: Settings,
    ) -> None:
        self._store = store
        self._fg = fortyguard
        self._guard = guard
        self._settings = settings
        self._tasks: dict[str, asyncio.Task] = {}
        self._limiter = SlidingWindowLimiter(settings.live_jobs_per_ip_per_hour, 3600)

    # --------------------------------------------------------------- public

    async def request(
        self, endpoint: str, payload: dict, cache_key: str, client_id: str,
        *, include_result: bool = True,
    ) -> dict[str, Any]:
        """Return a cached result, an existing job, or start a new paid job."""
        cached = await self._cached_result(cache_key)
        if cached is not None:
            return _envelope(status="completed", endpoint=endpoint, cached=True, result_row=cached,
                             cache_key=cache_key, include_result=include_result)

        async with self._guard.lock:  # dedupe check + reservation are atomic
            running = await self._store.select("api_jobs", {
                "select": "*", "cache_key": f"eq.{cache_key}",
                "status": f"in.({','.join(ACTIVE_STATUSES)})",
                "order": "created_at.desc", "limit": "1",
            })
            if running:
                job = running[0]
                self._ensure_polling(job)
                return _envelope_from_job(job)

            self._limiter.check_and_record(client_id)          # raises RateLimited
            ledger_id, _ = await self._guard.reserve(endpoint)  # raises BudgetExceeded
            try:
                job = await self._store.insert("api_jobs", {
                    "cache_key": cache_key, "endpoint": endpoint,
                    "status": "pending", "request_payload": payload,
                })
            except Exception:
                await self._guard.mark(ledger_id, "failed")  # nothing was submitted
                raise
        self._spawn(job["id"], self._run(job, ledger_id))
        return _envelope_from_job(job)

    async def get(self, job_id: str, *, include_result: bool = True) -> dict[str, Any] | None:
        rows = await self._store.select("api_jobs", {"select": "*", "id": f"eq.{job_id}"})
        if not rows:
            return None
        job = rows[0]
        if job["status"] == "completed":
            cached = await self._cached_result(job["cache_key"])
            return _envelope_from_job(job, result_row=cached, include_result=include_result)
        self._ensure_polling(job)
        return _envelope_from_job(job)

    async def lookup(self, cache_key: str) -> dict[str, Any]:
        """Free check: is this request cached, or already running? (No credits, no side effects.)"""
        cached = await self._store.select("api_results", {
            "select": "cache_key,created_at", "cache_key": f"eq.{cache_key}"})
        if cached:
            return {"cached": True, "running_job_id": None, "stored_at": cached[0]["created_at"]}
        running = await self._store.select("api_jobs", {
            "select": "id", "cache_key": f"eq.{cache_key}",
            "status": f"in.({','.join(ACTIVE_STATUSES)})", "limit": "1"})
        return {"cached": False, "running_job_id": running[0]["id"] if running else None,
                "stored_at": None}

    async def cached_keys(self, keys: list[str]) -> set[str]:
        if not keys:
            return set()
        rows = await self._store.select("api_results", {
            "select": "cache_key", "cache_key": f"in.({','.join(keys)})"})
        return {r["cache_key"] for r in rows}

    async def result_row(self, cache_key: str) -> dict | None:
        """Full stored result including the request payload (for the tile endpoint)."""
        rows = await self._store.select("api_results", {
            "select": "cache_key,endpoint,response,request_payload,activity_id,created_at",
            "cache_key": f"eq.{cache_key}"})
        return rows[0] if rows else None

    async def heatmap_requests(self) -> list[dict]:
        """Request payloads (no results) of every stored heatmap, for finding related maps."""
        return await self._store.select("api_results", {
            "select": "cache_key,created_at,request_payload", "endpoint": "eq./v1/heatmap",
            "order": "created_at.desc"})

    async def recover(self) -> None:
        """On startup: release reservations/jobs that were never submitted (not charged)."""
        cutoff = (datetime.now(timezone.utc) - STALE_AFTER).isoformat()
        released = await self._store.update(
            "credit_ledger",
            {"status": "eq.reserved", "activity_id": "is.null", "created_at": f"lt.{cutoff}"},
            {"status": "failed"},
        )
        abandoned = await self._store.update(
            "api_jobs",
            {"status": "eq.pending", "activity_id": "is.null", "created_at": f"lt.{cutoff}"},
            {"status": "failed", "error": "Interrupted before submission (not charged).",
             "updated_at": _now()},
        )
        if released or abandoned:
            log.info("Recovered %d stale reservations and %d stale jobs", len(released), len(abandoned))

    async def shutdown(self) -> None:
        for task in self._tasks.values():
            task.cancel()
        await asyncio.gather(*self._tasks.values(), return_exceptions=True)

    # ------------------------------------------------------------ internals

    async def _cached_result(self, cache_key: str) -> dict | None:
        rows = await self._store.select("api_results", {
            "select": "cache_key,endpoint,response,activity_id,created_at",
            "cache_key": f"eq.{cache_key}",
        })
        return rows[0] if rows else None

    def _spawn(self, job_id: str, coro) -> None:
        task = asyncio.create_task(coro)
        self._tasks[job_id] = task
        task.add_done_callback(lambda _t: self._tasks.pop(job_id, None))

    def _ensure_polling(self, job: dict) -> None:
        """Resume polling for a submitted job that has no live task (e.g. after a restart)."""
        if job["id"] in self._tasks or not job.get("activity_id"):
            return
        if job["status"] in ("submitted", "processing") and job.get("request_payload") is not None:
            self._spawn(job["id"], self._poll(job, ledger_id=None))

    async def _set_job(self, job_id: str, **values: Any) -> None:
        await self._store.update("api_jobs", {"id": f"eq.{job_id}"}, {**values, "updated_at": _now()})

    async def _mark_ledger(self, ledger_id: int | None, activity_id: str | None, status: str) -> None:
        if ledger_id is not None:
            await self._guard.mark(ledger_id, status, activity_id)
        elif activity_id:  # resumed after restart: find the row by activity id
            await self._store.update(
                "credit_ledger", {"activity_id": f"eq.{activity_id}"}, {"status": status}
            )
            if status == "completed":
                self._guard.invalidate_usage()

    async def _run(self, job: dict, ledger_id: int) -> None:
        job_id, endpoint = job["id"], job["endpoint"]
        try:
            activity_id = await self._fg.submit(endpoint, job["request_payload"])
        except FortyGuardRejected as exc:
            await self._set_job(job_id, status="failed", error=f"Rejected by FortyGuard: {exc}")
            await self._mark_ledger(ledger_id, None, "rejected")
            return
        except FortyGuardError as exc:
            await self._set_job(job_id, status="failed", error=f"Could not submit: {exc}")
            await self._mark_ledger(ledger_id, None, "failed")
            return
        except Exception:
            log.exception("Unexpected error submitting job %s", job_id)
            await self._set_job(job_id, status="failed", error="Internal error during submission.")
            await self._mark_ledger(ledger_id, None, "failed")
            return

        log.info("Job %s submitted to %s as activity %s", job_id, endpoint, activity_id)
        await self._set_job(job_id, status="submitted", activity_id=activity_id)
        await self._mark_ledger(ledger_id, activity_id, "submitted")
        await self._poll({**job, "activity_id": activity_id}, ledger_id)

    async def _poll(self, job: dict, ledger_id: int | None) -> None:
        job_id, activity_id = job["id"], job["activity_id"]
        await self._set_job(job_id, status="processing")
        try:
            result = await self._fg.wait_for(
                activity_id,
                poll_interval=self._settings.fortyguard_poll_interval_s,
                timeout=self._settings.fortyguard_task_timeout_s,
            )
        except TaskFailed as exc:
            await self._set_job(job_id, status="failed", error=f"{exc} (not charged)")
            await self._mark_ledger(ledger_id, activity_id, "failed")
            return
        except TaskTimeout:
            # Still running at FortyGuard; the next GET /api/jobs/{id} resumes polling.
            log.warning("Job %s (activity %s) still running; will resume on next poll", job_id, activity_id)
            return
        except FortyGuardError as exc:
            log.warning("Polling job %s failed transiently: %s", job_id, exc)
            return  # resumable: job stays 'processing' with its activity_id
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Unexpected error polling job %s", job_id)
            return

        try:
            await self._store.insert("api_results", {
                "cache_key": job["cache_key"], "endpoint": job["endpoint"],
                "request_payload": job["request_payload"], "response": result,
                "activity_id": activity_id,
            }, upsert_on="cache_key")
            await self._set_job(job_id, status="completed", error=None)
            await self._mark_ledger(ledger_id, activity_id, "completed")
        except Exception:
            # The task is already paid for; the job stays 'processing' with its
            # activity_id, so the next GET /api/jobs/{id} fetches and stores it again.
            log.exception("Could not store result for job %s (activity %s)", job_id, activity_id)
            return
        log.info("Job %s completed (activity %s)", job_id, activity_id)


def _envelope(
    *, status: str, endpoint: str, cached: bool = False, job_id: str | None = None,
    activity_id: str | None = None, error: str | None = None, result_row: dict | None = None,
    cache_key: str | None = None, include_result: bool = True,
) -> dict[str, Any]:
    response = (result_row or {}).get("response")
    return {
        "job_id": job_id,
        "status": status,
        "endpoint": endpoint,
        "cache_key": cache_key,
        "cached": cached,
        "activity_id": activity_id or (result_row or {}).get("activity_id"),
        "error": error,
        "summary": _summary(response),
        "result": response if include_result else None,
        "result_stored_at": (result_row or {}).get("created_at"),
        "source": "FortyGuard Temperature API",
    }


def _summary(response: dict | None) -> dict | None:
    """Small, always-included digest of a heatmap result (stats + tile count)."""
    if not isinstance(response, dict) or "map_data" not in response:
        return None
    stats = response.get("stats_data") or {}
    return {
        "n_tiles": len((response.get("map_data") or {}).get("features") or []),
        "temperature_stats": stats.get("temperature_stats"),
        "analysis_stats": {k: stats[k] for k in ("analytic_type", "units", "n_cells", "min",
                                                 "max", "mean") if k in stats} or None,
    }


def _envelope_from_job(job: dict, result_row: dict | None = None,
                       include_result: bool = True) -> dict[str, Any]:
    return _envelope(
        status=job["status"], endpoint=job["endpoint"], job_id=job["id"],
        activity_id=job.get("activity_id"), error=job.get("error"), result_row=result_row,
        cache_key=job.get("cache_key"), include_result=include_result,
    )
