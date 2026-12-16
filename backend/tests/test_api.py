import time

import pytest
from fastapi.testclient import TestClient

from app import main
from app.services.credit_guard import CreditGuard
from app.services.jobs import JobService
from tests.fakes import HEATMAP_RESULT, FakeStore, ScriptedFortyGuard, make_client
from tests.test_config import make_settings
from tests.test_models import DT, polygon

BODY = {"aoi": polygon(), "date_time": DT}


@pytest.fixture
def api(monkeypatch):
    settings = make_settings(fortyguard_poll_interval_s=0, live_jobs_per_ip_per_hour=50,
                             raw_api_enabled=True)  # most tests exercise the raw routes
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    fg = ScriptedFortyGuard()
    store = FakeStore()

    def fake_build(app, _settings, _http):
        client, _ = make_client(fg)
        guard = CreditGuard(store, client, settings)
        app.state.credit_guard = guard
        app.state.jobs = JobService(store, client, guard, settings)

    monkeypatch.setattr(main, "build_services", fake_build)
    with TestClient(main.create_app()) as client:  # runs lifespan
        yield client, fg, store


def wait_completed(client, job_id, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        body = client.get(f"/api/jobs/{job_id}").json()
        if body["status"] in ("completed", "failed"):
            return body
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def test_heatmap_202_then_completed_then_cached_200(api):
    client, fg, _ = api
    first = client.post("/api/heatmap", json=BODY)
    assert first.status_code == 202, first.text
    done = wait_completed(client, first.json()["job_id"])
    assert done["status"] == "completed" and done["result"] == HEATMAP_RESULT
    again = client.post("/api/heatmap", json=BODY)
    assert again.status_code == 200 and again.json()["cached"] is True
    assert len(fg.submissions) == 1


def test_invalid_request_is_422_and_never_reaches_fortyguard(api):
    client, fg, _ = api
    bad = {**BODY, "date_time": {"start_date": "2019-01-01", "filter_type": 3}}
    resp = client.post("/api/heatmap", json=bad)
    assert resp.status_code == 422
    assert "2021-01-01" in resp.text
    assert fg.calls == []


def test_budget_refusal_is_429_with_reason(api, monkeypatch):
    client, fg, store = api
    client.app.state.credit_guard._settings = make_settings(credit_daily_cap=0)
    resp = client.post("/api/heatmap", json=BODY)
    assert resp.status_code == 429
    assert resp.json()["error"] == "daily_cap"
    assert fg.submissions == []


def test_unknown_job_404_and_bad_id_422(api):
    client, _, _ = api
    assert client.get("/api/jobs/00000000-0000-0000-0000-000000000000").status_code == 404
    assert client.get("/api/jobs/not-a-uuid").status_code == 422


def test_credits_summary_hides_identifiers(api):
    client, _, _ = api
    resp = client.get("/api/credits")
    assert resp.status_code == 200
    body = resp.json()
    assert body["plan_type"] == "Premium" and body["credits_remaining"] == 995_780
    assert body["daily_cap"] is None  # no daily cap by default (owner decision)
    assert "sub_secret_should_not_leak" not in resp.text
    assert "subscription_id" not in body and "api_key" not in body


def test_environment_endpoint(api):
    client, fg, _ = api
    resp = client.post("/api/environment", json={"latitude": 33.4484, "longitude": -112.074,
                                                 "temperature": 35, "date_time": DT})
    assert resp.status_code == 202
    wait_completed(client, resp.json()["job_id"])
    assert fg.submissions[0].url.path == "/v1/env_params"


def test_services_unavailable_when_not_configured(monkeypatch):
    settings = make_settings(supabase_secret_key=None)
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    with TestClient(main.create_app()) as client:
        area = {"latitude": 33.4484, "longitude": -112.074, "size_km": 8,
                "date_time": {"start_date": "2025-07-15", "filter_type": 3}}
        assert client.post("/api/heatmap/area", json=area).status_code == 503
        assert client.get("/api/credits").status_code == 503
