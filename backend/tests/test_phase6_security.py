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
