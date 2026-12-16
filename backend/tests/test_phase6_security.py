"""Phase 6: production hardening (headers, body limit, docs, client IP, errors, report retention)."""

import os
import time

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app import main, security
from app.api import health
from app.reports import service as report_service
from app.reports.service import ReportService
from tests.test_config import make_settings


def make_client(monkeypatch, **overrides):
    settings = make_settings(**overrides)
    for mod in (main, health, security):
        monkeypatch.setattr(mod, "get_settings", lambda: settings)
    monkeypatch.setattr(main, "build_services", lambda app, s, http: None)  # no external services
    return TestClient(main.create_app())


def test_security_headers_dev_and_production(monkeypatch):
    dev = make_client(monkeypatch).get("/health")
    assert dev.headers["x-content-type-options"] == "nosniff" and dev.headers["x-frame-options"] == "DENY"
    assert "content-security-policy" not in dev.headers  # would break /docs in development
    prod = make_client(monkeypatch, app_env="production").get("/health")
    assert prod.headers["content-security-policy"].startswith("default-src 'none'")
    assert "max-age" in prod.headers["strict-transport-security"]


def test_docs_disabled_in_production(monkeypatch):
    assert make_client(monkeypatch).get("/docs").status_code == 200
    prod = make_client(monkeypatch, app_env="production")
    assert prod.get("/docs").status_code == 404 and prod.get("/openapi.json").status_code == 404


def test_oversized_body_rejected_before_parsing(monkeypatch):
    client = make_client(monkeypatch, max_request_bytes=1000)
    resp = client.post("/api/chat", content=b"x" * 5000, headers={"content-type": "application/json"})
    assert resp.status_code == 413 and resp.json()["error"] == "too_large"


def test_chunked_oversized_body_rejected(monkeypatch):
    client = make_client(monkeypatch, max_request_bytes=1000)

    def chunks():
        for _ in range(10):
            yield b"y" * 500

    resp = client.post("/api/chat", content=chunks(), headers={"content-type": "application/json"})
    assert resp.status_code == 413


def test_untrusted_host_rejected(monkeypatch):
    client = make_client(monkeypatch, allowed_hosts=["api.example.org"])
    assert client.get("/health", headers={"host": "evil.test"}).status_code == 400
    assert client.get("/health", headers={"host": "api.example.org"}).status_code == 200


def test_unhandled_errors_hide_details(monkeypatch):
    app = make_client(monkeypatch).app

    @app.get("/boom")
    def boom():
        raise RuntimeError("secret internal detail")

    resp = TestClient(app, raise_server_exceptions=False).get("/boom")
    assert resp.status_code == 500 and "secret" not in resp.text and resp.json()["error"] == "internal"


def _request(peer: str, xff: str | None = None) -> Request:
    headers = [(b"x-forwarded-for", xff.encode())] if xff else []
    return Request({"type": "http", "client": (peer, 1234), "headers": headers})


@pytest.mark.parametrize("proxies, peer, xff, expected", [
    ([], "203.0.113.9", "1.2.3.4", "203.0.113.9"),                       # no proxy configured: header ignored
    (["10.0.0.0/8"], "198.51.100.7", "1.2.3.4", "198.51.100.7"),          # peer is not our proxy: header ignored
    (["10.0.0.0/8"], "10.1.2.3", "1.2.3.4", "1.2.3.4"),                   # via our proxy
    (["10.0.0.0/8"], "10.1.2.3", "6.6.6.6, 1.2.3.4", "1.2.3.4"),          # spoofed left part is skipped
    (["10.0.0.0/8"], "10.1.2.3", "1.2.3.4, 10.9.9.9", "1.2.3.4"),         # chained proxies
    (["10.0.0.0/8"], "10.1.2.3", "not-an-ip", "10.1.2.3"),                # malformed: fall back
    (["10.0.0.0/8"], "10.1.2.3", None, "10.1.2.3"),
])
def test_client_ip(monkeypatch, proxies, peer, xff, expected):
    settings = make_settings(trusted_proxies=proxies)
    monkeypatch.setattr(security, "get_settings", lambda: settings)
    security._networks.cache_clear()
    assert security.client_ip(_request(peer, xff)) == expected


def test_report_cleanup_by_age_and_size(tmp_path, monkeypatch):
    monkeypatch.setattr(report_service, "REPORT_DIR", tmp_path)
    now = time.time()

    def make(name, age_days, kb):
        pdf = tmp_path / f"{name}.pdf"
        pdf.write_bytes(b"x" * kb * 1024)
        (tmp_path / f"{name}.json").write_text("{}")
        os.utime(pdf, (now - age_days * 86400, now - age_days * 86400))

    make("old", 8, 10)
    make("mid", 3, 600)
    make("new", 1, 600)
    svc = ReportService(None, None, retention_days=7, max_total_mb=1.0)
    assert svc.cleanup(now) == 2  # "old" by age, then "mid" (oldest) to get under 1 MB
    assert sorted(f.name for f in tmp_path.iterdir()) == ["new.json", "new.pdf"]


def test_readiness_is_cached(monkeypatch):
    calls = []

    async def fake_check(client, settings):
        calls.append(1)
        return {"ok": True}

    monkeypatch.setattr(health, "check_supabase", fake_check)
    client = make_client(monkeypatch)
    assert client.get("/health/ready").status_code == 200
    assert client.get("/health/ready").status_code == 200
    assert len(calls) == 1


def test_assistant_style_malformed_key_is_not_looked_up():
    import asyncio

    class Jobs:
        async def result_row(self, key):
            raise AssertionError("must not query storage with a malformed key")

    svc = ReportService(Jobs(), None)
    assert asyncio.run(svc.compact("abc&select=*")) is None


# ------------------------------------------------- raw-data restrictions (owner decision)

from tests.fakes import FakeStore, ScriptedFortyGuard, make_client as make_fg_client  # noqa: E402
from tests.test_api import BODY, wait_completed  # noqa: E402


@pytest.fixture
def public_api(monkeypatch):
    """The data API with RAW_API_ENABLED left at its default (off), as in production."""
    from app.services.credit_guard import CreditGuard
    from app.services.jobs import JobService
    settings = make_settings(fortyguard_poll_interval_s=0, live_jobs_per_ip_per_hour=50)
    assert settings.raw_api_enabled is False
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    fg, store = ScriptedFortyGuard(), FakeStore()

    def fake_build(app, _s, _http):
        client, _ = make_fg_client(fg)
        app.state.credit_guard = CreditGuard(store, client, settings)
        app.state.jobs = JobService(store, client, app.state.credit_guard, settings)

    monkeypatch.setattr(main, "build_services", fake_build)
    with TestClient(main.create_app()) as client:
        yield client, fg, store


def test_raw_pass_through_routes_are_off_by_default(public_api):
    client, fg, _ = public_api
    assert client.post("/api/heatmap", json=BODY).status_code == 404
    env = {"latitude": 33.45, "longitude": -112.07, "temperature": 40,
           "date_time": {"start_date": "2025-07-15", "filter_type": 3}}
    assert client.post("/api/environment", json=env).status_code == 404
    assert fg.calls == []


def test_raw_heatmap_response_is_withheld_but_summary_kept(public_api):
    client, fg, _ = public_api
    area = {"latitude": 33.4484, "longitude": -112.074, "size_km": 8,
            "date_time": {"start_date": "2025-07-15", "filter_type": 3}}
    first = client.post("/api/heatmap/area?include_result=true", json=area)
    assert first.status_code == 202
    done = wait_completed(client, first.json()["job_id"])  # polls /api/jobs/{id} (include_result defaults to true)
    assert done["status"] == "completed" and done["result"] is None and done["summary"]["n_tiles"] >= 1
    again = client.post("/api/heatmap/area?include_result=true", json=area).json()
    assert again["cached"] is True and again["result"] is None
    assert client.get(f"/api/heatmap/{done['cache_key']}/tiles").status_code == 200  # the map still works


def test_tiles_route_is_rate_limited(public_api, monkeypatch):
    from app.api import fortyguard
    from app.services.rate_limit import SlidingWindowLimiter
    monkeypatch.setattr(fortyguard, "_tiles_limit", SlidingWindowLimiter(limit=2, window_s=600))
    client, *_ = public_api
    codes = [client.get(f"/api/heatmap/{'a' * 64}/tiles").status_code for _ in range(3)]
    assert codes[:2] == [404, 404] and codes[2] == 429


def test_raw_routes_do_not_exist_even_for_invalid_bodies(public_api):
    client, *_ = public_api
    assert client.post("/api/heatmap", json={}).status_code == 404       # not 422: no schema leak
    assert client.post("/api/environment", json={}).status_code == 404
