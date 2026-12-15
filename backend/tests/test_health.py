import asyncio

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.api import health
from app.storage import supabase
from tests.test_config import make_settings


@pytest.fixture
def client(monkeypatch):
    settings = make_settings()
    monkeypatch.setattr(health, "get_settings", lambda: settings)
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    return TestClient(main.create_app())


def fake_supabase(handler):
    """Patch httpx.AsyncClient inside the health module with a mock transport."""
    real_client = httpx.AsyncClient

    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(*args, **kwargs)

    return factory


def test_liveness(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_ready_when_all_tables_exist(client, monkeypatch):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=[])

    monkeypatch.setattr(health.httpx, "AsyncClient", fake_supabase(handler))
    resp = client.get("/health/ready")
    body = resp.json()
    assert resp.status_code == 200, body
    assert body["status"] == "ready"
    assert {r.url.path for r in seen} == {f"/rest/v1/{t}" for t in supabase.EXPECTED_TABLES}
    # secret key is sent as `apikey`; sb_secret keys are not JWTs, so no Bearer header
    assert all(r.headers["apikey"] == "sb_secret_test" for r in seen)
    assert all("authorization" not in r.headers for r in seen)


def test_not_ready_when_tables_missing(client, monkeypatch):
    monkeypatch.setattr(
        health.httpx, "AsyncClient",
        fake_supabase(lambda r: httpx.Response(404, json={"message": "relation does not exist"})),
    )
    resp = client.get("/health/ready")
    assert resp.status_code == 503
    db = resp.json()["checks"]["database"]
    assert db["ok"] is False
    assert db["missing_tables"] == list(supabase.EXPECTED_TABLES)


def test_not_ready_when_key_rejected(client, monkeypatch):
    monkeypatch.setattr(
        health.httpx, "AsyncClient", fake_supabase(lambda r: httpx.Response(401, json={}))
    )
    resp = client.get("/health/ready")
    assert resp.status_code == 503
    assert resp.json()["checks"]["database"]["error"] == "unauthorized"


def test_not_ready_when_unreachable(client, monkeypatch):
    def handler(request):
        raise httpx.ConnectError("boom", request=request)

    monkeypatch.setattr(health.httpx, "AsyncClient", fake_supabase(handler))
    resp = client.get("/health/ready")
    assert resp.status_code == 503
    assert resp.json()["checks"]["database"]["error"] == "ConnectError"


def test_not_configured_makes_no_request():
    settings = make_settings(supabase_secret_key=None)

    def handler(request):
        raise AssertionError("no request expected")

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            return await supabase.check_supabase(c, settings)

    result = asyncio.run(run())
    assert result["ok"] is False and result["error"] == "not_configured"


def test_legacy_jwt_key_also_sends_bearer():
    settings = make_settings(supabase_secret_key="eyJhbGciOi.test.jwt")
    headers = supabase.auth_headers(settings)
    assert headers["Authorization"] == "Bearer eyJhbGciOi.test.jwt"
