import asyncio

import httpx
import pytest

from app.integrations.fortyguard.client import FortyGuardRejected, TaskFailed, TaskTimeout
from tests.fakes import HEATMAP_RESULT, ScriptedFortyGuard, make_client


def run(coro):
    return asyncio.run(coro)


def test_submit_sends_api_key_and_returns_activity_id():
    fg = ScriptedFortyGuard()

    async def go():
        client, http = make_client(fg)
        async with http:
            return await client.submit("/v1/heatmap", {"x": 1})

    assert run(go()) == "act-1"
    assert fg.calls[0].headers["api-key"] == "fg-test-key"


def test_submit_4xx_is_rejected_not_retried():
    fg = ScriptedFortyGuard()
    fg.submit_status = 400

    async def go():
        client, http = make_client(fg)
        async with http:
            await client.submit("/v1/heatmap", {})

    with pytest.raises(FortyGuardRejected, match="bad request"):
        run(go())
    assert len(fg.calls) == 1


def test_429_is_retried_then_succeeds():
    responses = [httpx.Response(429), httpx.Response(200, json={"data": {"activity_id": "a"}})]
    seen = []

    def handler(request):
        seen.append(request)
        return responses.pop(0)

    async def go():
        client, http = make_client(handler)
        async with http:
            return await client.submit("/v1/heatmap", {})

    assert run(go()) == "a" and len(seen) == 2


def test_wait_for_tolerates_404_then_returns_result():
    fg = ScriptedFortyGuard()

    async def go():
        client, http = make_client(fg)
        async with http:
            return await client.wait_for("act-1", poll_interval=0, timeout=5)

    assert run(go()) == HEATMAP_RESULT


def test_wait_for_failed_status_raises():
    fg = ScriptedFortyGuard()
    fg.status_sequence = [(200, {"status": "Failed", "message": "no data available"})]

    async def go():
        client, http = make_client(fg)
        async with http:
            await client.wait_for("act-1", poll_interval=0, timeout=5)

    with pytest.raises(TaskFailed, match="no data available"):
        run(go())


def test_wait_for_times_out():
    fg = ScriptedFortyGuard()
    fg.status_sequence = [(200, {"status": "Processing"})]

    async def go():
        client, http = make_client(fg)
        async with http:
            await client.wait_for("act-1", poll_interval=0, timeout=0)

    with pytest.raises(TaskTimeout):
        run(go())
