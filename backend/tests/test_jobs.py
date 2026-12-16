import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from app.services.credit_guard import BudgetExceeded, CreditGuard
from app.services.jobs import JobService
from app.services.rate_limit import RateLimited, SlidingWindowLimiter
from tests.fakes import HEATMAP_RESULT, FakeStore, ScriptedFortyGuard, make_client
from tests.test_config import make_settings

PAYLOAD = {"polygon_aoi": {"type": "FeatureCollection"}, "date_time": {"start_date": "2025-07-15",
           "filter_type": 3}, "granularity": 100, "analytic_type": "tcm"}


def build(fg=None, **settings_overrides):
    settings = make_settings(fortyguard_poll_interval_s=0, fortyguard_task_timeout_s=5,
                             **settings_overrides)
    fg = fg or ScriptedFortyGuard()
    client, http = make_client(fg)
    store = FakeStore()
    guard = CreditGuard(store, client, settings)
    return JobService(store, client, guard, settings), store, fg, http


async def drain(jobs: JobService):
    while jobs._tasks:
        await asyncio.gather(*list(jobs._tasks.values()), return_exceptions=True)


def test_new_job_runs_to_completion_and_records_credits():
    async def go():
        jobs, store, fg, http = build()
        async with http:
            first = await jobs.request("/v1/heatmap", PAYLOAD, "key-1", "1.1.1.1")
            assert first["status"] == "pending" and first["job_id"]
            await drain(jobs)
            done = await jobs.get(first["job_id"])
            return first, done, store, fg

    first, done, store, fg = asyncio.run(go())
    assert done["status"] == "completed" and done["result"] == HEATMAP_RESULT
    assert done["activity_id"] == "act-1" and done["cached"] is False
    assert len(fg.submissions) == 1
    assert fg.submissions[0].url.path == "/v1/heatmap"
    [ledger] = store.tables["credit_ledger"]
    assert ledger["status"] == "completed" and ledger["credits_estimated"] == 4220
    assert ledger["activity_id"] == "act-1"
    [result] = store.tables["api_results"]
    assert result["request_payload"] == PAYLOAD


def test_repeat_request_is_served_from_cache_without_spending():
    async def go():
        jobs, store, fg, http = build()
        async with http:
            await jobs.request("/v1/heatmap", PAYLOAD, "key-1", "ip")
            await drain(jobs)
            again = await jobs.request("/v1/heatmap", PAYLOAD, "key-1", "ip")
            return again, store, fg

    again, store, fg = asyncio.run(go())
    assert again["status"] == "completed" and again["cached"] is True
    assert again["result"] == HEATMAP_RESULT
    assert len(fg.submissions) == 1 and len(store.tables["credit_ledger"]) == 1


def test_identical_in_flight_request_reuses_running_job():
    async def go():
        jobs, store, fg, http = build()
        async with http:
            a = await jobs.request("/v1/heatmap", PAYLOAD, "key-1", "ip-a")
            b = await jobs.request("/v1/heatmap", PAYLOAD, "key-1", "ip-b")
            await drain(jobs)
            return a, b, fg, store

    a, b, fg, store = asyncio.run(go())
    assert a["job_id"] == b["job_id"]
    assert len(fg.submissions) == 1 and len(store.tables["credit_ledger"]) == 1


def test_daily_cap_blocks_before_any_api_call():
    async def go():
        jobs, store, fg, http = build(credit_daily_cap=5000)
        async with http:
            await store.insert("credit_ledger", {"endpoint": "/v1/heatmap",
                                                 "credits_estimated": 4220, "status": "completed"})
            with pytest.raises(BudgetExceeded) as err:
                await jobs.request("/v1/heatmap", PAYLOAD, "key-2", "ip")
            return err.value, fg, store

    err, fg, store = asyncio.run(go())
    assert err.code == "daily_cap"
    assert fg.calls == [] and store.tables["api_jobs"] == []


def test_failed_and_rejected_reservations_do_not_count_towards_cap():
    async def go():
        jobs, store, fg, http = build(credit_daily_cap=5000)
        async with http:
            for status in ("failed", "rejected"):
                await store.insert("credit_ledger", {"endpoint": "/v1/heatmap",
                                                     "credits_estimated": 4220, "status": status})
            return await jobs.request("/v1/heatmap", PAYLOAD, "key-2", "ip")

    assert asyncio.run(go())["status"] == "pending"


def test_reserve_floor_blocks():
    async def go():
        jobs, _, fg, http = build(credit_min_reserve=995_000)
        async with http:
            with pytest.raises(BudgetExceeded) as err:
                await jobs.request("/v1/heatmap", PAYLOAD, "key-3", "ip")
            return err.value, fg

    err, fg = asyncio.run(go())
    assert err.code == "reserve_floor" and fg.submissions == []


def test_unknown_balance_fails_closed():
    fg = ScriptedFortyGuard()
    fg.usage_status = 500

    async def go():
        jobs, _, fg_, http = build(fg)
        async with http:
            with pytest.raises(BudgetExceeded) as err:
                await jobs.request("/v1/heatmap", PAYLOAD, "key-4", "ip")
            return err.value

    assert asyncio.run(go()).code == "balance_unknown"
    assert fg.submissions == []


def test_rejected_submission_marks_job_failed_and_ledger_rejected():
    fg = ScriptedFortyGuard()
    fg.submit_status = 400

    async def go():
        jobs, store, _, http = build(fg)
        async with http:
            job = await jobs.request("/v1/heatmap", PAYLOAD, "key-5", "ip")
            await drain(jobs)
            return await jobs.get(job["job_id"]), store

    job, store = asyncio.run(go())
    assert job["status"] == "failed" and "Rejected" in job["error"]
    assert store.tables["credit_ledger"][0]["status"] == "rejected"


def test_failed_task_is_marked_not_charged():
    fg = ScriptedFortyGuard()
    fg.status_sequence = [(200, {"status": "Failed", "message": "no data"})]

    async def go():
        jobs, store, _, http = build(fg)
        async with http:
            job = await jobs.request("/v1/heatmap", PAYLOAD, "key-6", "ip")
            await drain(jobs)
            return await jobs.get(job["job_id"]), store

    job, store = asyncio.run(go())
    assert job["status"] == "failed" and "not charged" in job["error"]
    assert store.tables["credit_ledger"][0]["status"] == "failed"
    assert store.tables["api_results"] == []


def test_polling_resumes_after_restart_from_stored_activity_id():
    async def go():
        jobs, store, fg, http = build()
        async with http:
            job = await store.insert("api_jobs", {
                "cache_key": "key-7", "endpoint": "/v1/heatmap", "status": "processing",
                "activity_id": "act-99", "request_payload": PAYLOAD})
            await store.insert("credit_ledger", {"endpoint": "/v1/heatmap", "credits_estimated": 4220,
                                                 "status": "submitted", "activity_id": "act-99"})
            first = await jobs.get(job["id"])     # triggers resume
            await drain(jobs)
            return first, await jobs.get(job["id"]), store, fg

    first, done, store, fg = asyncio.run(go())
    assert first["status"] == "processing"
    assert done["status"] == "completed" and done["result"] == HEATMAP_RESULT
    assert fg.submissions == []  # never re-submitted (no double charge)
    assert store.tables["credit_ledger"][0]["status"] == "completed"


def test_recover_releases_stale_unsubmitted_reservations():
    async def go():
        jobs, store, _, http = build()
        old = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        async with http:
            await store.insert("credit_ledger", {"endpoint": "/v1/heatmap", "credits_estimated": 4220,
                                                 "status": "reserved", "created_at": old})
            await store.insert("credit_ledger", {"endpoint": "/v1/heatmap", "credits_estimated": 4220,
                                                 "status": "reserved"})  # recent: keep
            await store.insert("api_jobs", {"cache_key": "k", "endpoint": "/v1/heatmap",
                                            "status": "pending", "created_at": old})
            await jobs.recover()
        return store

    store = asyncio.run(go())
    assert [r["status"] for r in store.tables["credit_ledger"]] == ["failed", "reserved"]
    assert store.tables["api_jobs"][0]["status"] == "failed"


def test_per_ip_rate_limit_applies_to_new_jobs_only():
    async def go():
        jobs, _, _, http = build(live_jobs_per_ip_per_hour=1)
        async with http:
            await jobs.request("/v1/heatmap", PAYLOAD, "key-a", "ip")
            await drain(jobs)
            cached = await jobs.request("/v1/heatmap", PAYLOAD, "key-a", "ip")  # free
            with pytest.raises(RateLimited):
                await jobs.request("/v1/heatmap", PAYLOAD, "key-b", "ip")
            return cached

    assert asyncio.run(go())["cached"] is True


def test_sliding_window_expires():
    limiter = SlidingWindowLimiter(limit=1, window_s=10)
    limiter.check_and_record("a", now=0)
    with pytest.raises(RateLimited):
        limiter.check_and_record("a", now=5)
    limiter.check_and_record("a", now=10)


def test_reservation_released_if_job_row_cannot_be_written():
    async def go():
        jobs, store, fg, http = build()
        real_insert = store.insert

        async def failing_insert(table, row, **kw):
            if table == "api_jobs":
                raise RuntimeError("column request_payload does not exist")
            return await real_insert(table, row, **kw)

        store.insert = failing_insert
        async with http:
            with pytest.raises(RuntimeError):
                await jobs.request("/v1/heatmap", PAYLOAD, "key-z", "ip")
        return store, fg

    store, fg = asyncio.run(go())
    assert store.tables["credit_ledger"][0]["status"] == "failed"
    assert fg.submissions == []


def test_no_daily_cap_by_default():
    from app.config import Settings
    assert Settings(_env_file=None).credit_daily_cap is None
    jobs, store, fg, http = build()
    assert jobs._guard.within_daily_cap(10**9, 4220)
    jobs2, *_ = build(credit_daily_cap=5000)
    assert not jobs2._guard.within_daily_cap(1000, 4220) and jobs2._guard.within_daily_cap(0, 4220)
