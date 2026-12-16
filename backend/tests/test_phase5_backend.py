"""Phase 5: reports, grounded assistant tool loop (mocked Qwen), chat route, MCP client."""

import asyncio
import json
from datetime import timedelta

import httpx
import pytest

from app.api import reports as reports_api
from app.integrations.fortyguard.models import utc_today
from app.integrations.fortyguard_mcp import FortyGuardMcp, McpError
from app.integrations.qwen import QwenError
from app.reports import service as report_service
from app.reports.service import ReportService
from app.services.areas import AreaHeatmapRequest
from app.services.assistant import Assistant
from app.services.tiles import COMPACT_CACHE
from tests.test_api import api  # noqa: F401  (fixture)
from tests.test_phase4_backend import blocks, grid_tiles, store_map

LAT, LON = 33.4134, -111.9860


def area_key(day: str, size_km: int = 8) -> str:
    return AreaHeatmapRequest(latitude=LAT, longitude=LON, size_km=size_km,
                              date_time={"start_date": day, "filter_type": 3}).to_heatmap_request().cache_key()


@pytest.fixture(autouse=True)
def isolated_reports(tmp_path, monkeypatch):
    monkeypatch.setattr(report_service, "REPORT_DIR", tmp_path)
    monkeypatch.setattr(reports_api, "REPORT_DIR", tmp_path)
    COMPACT_CACHE.clear()
    yield tmp_path
    COMPACT_CACHE.clear()


class ScriptedQwen:
    """Returns pre-scripted assistant messages and records what it was sent."""

    def __init__(self, replies: list[dict]) -> None:
        self.replies = list(replies)
        self.sent: list[list[dict]] = []

    async def chat(self, messages, tools=None, **_):
        self.sent.append(json.loads(json.dumps(messages)))
        if not self.replies:
            raise AssertionError("Qwen called more times than scripted")
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return {"message": reply, "finish_reason": "tool_calls" if reply.get("tool_calls") else "stop",
                "usage": {"total_tokens": 10}}


def call(name: str, **args) -> dict:
    return {"role": "assistant", "content": "", "tool_calls": [
        {"id": f"c-{name}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


def say(text: str) -> dict:
    return {"role": "assistant", "content": text}


class NoMcp:
    async def credit_balance(self):
        raise McpError("offline")


@pytest.fixture
def wired(api):  # noqa: F811
    """The phase-4 test app plus report service and an assistant whose Qwen is swapped per test."""
    client, fg, store = api
    st = client.app.state
    st.reports = ReportService(st.jobs, st.credit_guard)
    st.assistant = Assistant(ScriptedQwen([]), None, st.jobs, st.credit_guard, st.reports, NoMcp())

    def script(*replies):
        q = ScriptedQwen(list(replies))
        st.assistant._qwen = q
        return q

    return client, fg, store, script


def ask(client, text, context=None):
    return client.post("/api/chat", json={"messages": [{"role": "user", "content": text}],
                                          "context": context or {"unit": "F"}})


# ------------------------------------------------------------------ reports


def test_templates_listed(wired):
    client, *_ = wired
    assert [t["id"] for t in client.get("/api/reports/templates").json()] == ["overview", "over_time", "hotspot_brief"]


def test_over_time_prepare_lists_missing_days_skips_future_and_is_free(wired):
    client, fg, store, _ = wired
    store_map(store, area_key("2025-07-15"), grid_tiles(n=10))
    plan = client.post("/api/reports/prepare", json={"template": "over_time", "latitude": LAT, "longitude": LON,
                                                     "target_date": "2025-07-15", "days_before": 2,
                                                     "days_after": 0}).json()
    assert plan["ready"] is False
    assert [m["date"] for m in plan["missing_required"]] == ["2025-07-13", "2025-07-14"]
    assert plan["estimated_credits"] == 2 * 4220 and fg.calls == []

    today = utc_today()
    future = client.post("/api/reports/prepare", json={"template": "over_time", "latitude": LAT, "longitude": LON,
                                                       "target_date": today.isoformat(), "days_before": 0,
                                                       "days_after": 2}).json()
    assert len(future["notes"]) == 2 and all("future" in n for n in future["notes"])
    assert [m["date"] for m in future["missing_required"]] == [today.isoformat()]


def test_generate_409_when_data_missing(wired):
    client, fg, *_ = wired
    resp = client.post("/api/reports/generate", json={"template": "over_time", "latitude": LAT, "longitude": LON,
                                                      "target_date": "2025-07-15", "days_before": 1, "days_after": 0})
    assert resp.status_code == 409 and len(resp.json()["missing_required"]) == 2 and fg.calls == []


def test_overview_without_map_is_422(wired):
    client, *_ = wired
    resp = client.post("/api/reports/generate", json={"template": "overview"})
    assert resp.status_code == 422 and "saved map" in resp.text


@pytest.mark.parametrize("template", ["overview", "hotspot_brief"])
def test_single_map_reports_generate_a_real_pdf(wired, isolated_reports, template):
    client, fg, store, _ = wired
    key = "a" * 64
    store_map(store, key, grid_tiles(n=30, value=blocks))
    out = client.post("/api/reports/generate", json={"template": template, "cache_key": key,
                                                     "label": "Test area", "unit": "C"})
    assert out.status_code == 200, out.text
    meta = out.json()
    assert meta["pages"] >= 2 and meta["url"] == f"/api/reports/{meta['report_id']}.pdf"
    pdf = client.get(meta["url"])
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF") and b"/Image" in pdf.content  # charts/maps embedded
    assert "Test-area" in pdf.headers["content-disposition"] or ".pdf" in pdf.headers["content-disposition"]
    assert fg.calls == []


def test_over_time_report_from_saved_days(wired):
    client, fg, store, _ = wired
    for i, day in enumerate(["2025-07-14", "2025-07-15"]):
        store_map(store, area_key(day), grid_tiles(n=20, value=lambda r, c, i=i: 30.0 + i + r * 0.1), date=day)
    out = client.post("/api/reports/generate", json={"template": "over_time", "latitude": LAT, "longitude": LON,
                                                     "target_date": "2025-07-15", "days_before": 1, "days_after": 0,
                                                     "label": "Phoenix"})
    assert out.status_code == 200, out.text
    assert client.get(out.json()["url"]).content.startswith(b"%PDF") and fg.calls == []


def test_download_rejects_bad_and_unknown_ids(wired):
    client, *_ = wired
    assert client.get("/api/reports/not-an-id.pdf").status_code == 422
    assert client.get(f"/api/reports/{'0' * 32}.pdf").status_code == 404


# ---------------------------------------------------------------- assistant


def test_check_area_on_saved_map_answers_from_data_and_shows_it(wired):
    client, fg, store, script = wired
    store_map(store, area_key("2025-07-15"), grid_tiles(n=10, value=lambda r, c: 30.0 + r))
    q = script(call("check_area", latitude=LAT, longitude=LON, date="2025-07-15", label="Tempe"),
               say("It averaged 34.5 °C."))
    body = ask(client, "How hot was Tempe on 15 July 2025?").json()
    assert body["reply"] == "It averaged 34.5 °C." and body["tools_used"] == ["check_area"]
    assert body["actions"][0]["type"] == "show_area" and body["actions"][0]["label"] == "Tempe"
    tool_msg = json.loads(q.sent[1][-1]["content"])
    assert tool_msg["saved"] is True and tool_msg["statistics_celsius"]["average_temperature"]["max_c"] == 39.0
    assert fg.calls == []


def test_paid_work_is_only_proposed_never_run(wired):
    client, fg, _, script = wired
    q = script(call("check_area", latitude=LAT, longitude=LON, date="2025-07-10"),
               call("propose_paid_action", kind="map", latitude=LAT, longitude=LON, date="2025-07-10", label="Tempe"),
               say("Creating this map costs 4,220 credits. Please confirm."))
    body = ask(client, "Make a map of Tempe for 10 July 2025").json()
    assert json.loads(q.sent[1][-1]["content"])["saved"] is False
    confirm = [a for a in body["actions"] if a["type"] == "confirm_paid"]
    assert len(confirm) == 1 and confirm[0]["credits"] == 4220 and confirm[0]["endpoint"] == "/api/heatmap/area"
    assert confirm[0]["body"]["date_time"]["start_date"] == "2025-07-10"
    assert fg.calls == []  # nothing submitted to FortyGuard


def test_future_dates_are_refused_as_forecasts(wired):
    client, fg, _, script = wired
    tomorrow = (utc_today() + timedelta(days=1)).isoformat()
    q = script(call("check_area", latitude=LAT, longitude=LON, date=tomorrow), say("Forecasts are not available."))
    ask(client, "How hot will Tempe be tomorrow?")
    assert "future" in json.loads(q.sent[1][-1]["content"])["error"] and fg.calls == []


def test_create_report_uses_current_map_and_returns_download(wired):
    client, _, store, script = wired
    key = "b" * 64
    store_map(store, key, grid_tiles(n=30, value=blocks))
    script(call("create_report", template="overview"), say("Your report is ready."))
    body = ask(client, "Make a report of this area",
               {"unit": "F", "map": {"cache_key": key, "label": "Downtown", "size_km": 8}}).json()
    report = [a for a in body["actions"] if a["type"] == "report"]
    assert len(report) == 1 and client.get(report[0]["url"]).content.startswith(b"%PDF")


def test_create_report_with_missing_days_asks_for_confirmation(wired):
    client, fg, _, script = wired
    script(call("create_report", template="over_time", latitude=LAT, longitude=LON, target_date="2025-07-15",
                days_before=1, days_after=0), say("Two maps are missing (8,440 credits)."))
    body = ask(client, "Compare Tempe over the day before 15 July 2025").json()
    need = [a for a in body["actions"] if a["type"] == "report_needs_data"]
    assert need and need[0]["credits"] == 8440 and len(need[0]["missing"]) == 2 and fg.calls == []


def test_unknown_tool_and_bad_arguments_do_not_crash(wired):
    client, _, _, script = wired
    q = script({"role": "assistant", "content": "", "tool_calls": [
        {"id": "1", "type": "function", "function": {"name": "delete_everything", "arguments": "{}"}},
        {"id": "2", "type": "function", "function": {"name": "check_area", "arguments": "not json"}}]},
        say("Sorry."))
    assert ask(client, "hi").json()["reply"] == "Sorry."
    results = [json.loads(m["content"]) for m in q.sent[1] if m["role"] == "tool"]
    assert results[0]["error"].startswith("unknown tool") and "error" in results[1]


def test_step_limit_ends_the_loop(wired):
    client, _, _, script = wired
    script(*[call("get_credit_balance")] * 8)
    body = ask(client, "loop").json()
    assert "step limit" in body["reply"] and len(body["tools_used"]) == 8


def test_context_is_sanitised_before_reaching_the_model(wired):
    client, _, _, script = wired
    q = script(say("ok"))
    ask(client, "hi", {"unit": "C", "map": {"cache_key": "x" * 10, "label": "bad"},
                       "selection": {"latitude": 33.4, "longitude": -112.0, "label": "A" * 500}, "secret": "zzz"})
    ctx = q.sent[0][1]["content"]
    assert "°C" in ctx and "No map is currently shown" in ctx and "zzz" not in ctx and "A" * 121 not in ctx


# --------------------------------------------------------------- chat route


def test_chat_validation_and_errors(wired):
    client, _, _, script = wired
    bad = client.post("/api/chat", json={"messages": [{"role": "assistant", "content": "x"}]})
    assert bad.status_code == 422
    too_long = client.post("/api/chat", json={"messages": [{"role": "user", "content": "x" * 4001}]})
    assert too_long.status_code == 422
    script(QwenError("AI service error (HTTP 400) Access denied"))
    resp = ask(client, "hi")
    assert resp.status_code == 502 and "temporarily unavailable" in resp.json()["detail"]
    assert "Access denied" not in resp.text  # provider details are not exposed


def test_chat_503_without_assistant(api):  # noqa: F811
    client, *_ = api
    assert ask(client, "hi").status_code == 503


# --------------------------------------------------------------- MCP client


def test_mcp_client_initialises_once_and_parses_sse():
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append(body)
        if body["method"] == "initialize":
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "result": {
                "protocolVersion": "2025-06-18", "serverInfo": {"name": "fg"}}})
        if body["method"] == "notifications/initialized":
            return httpx.Response(202)
        payload = {"jsonrpc": "2.0", "id": body["id"], "result": {
            "content": [{"type": "text", "text": json.dumps({"available_credits": 123})}]}}
        return httpx.Response(200, text=f"event: message\ndata: {json.dumps(payload)}\n\n",
                              headers={"content-type": "text/event-stream"})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            mcp = FortyGuardMcp(http, "key", endpoint="https://mcp.test/mcp")
            assert (await mcp.credit_balance()) == {"available_credits": 123}
            assert (await mcp.credit_balance()) == {"available_credits": 123}
            with pytest.raises(McpError, match="not allowed"):
                await mcp.call_tool("heatmap_create", {})

    asyncio.run(run())
    assert [b["method"] for b in seen] == ["initialize", "notifications/initialized", "tools/call", "tools/call"]


def test_mcp_tool_error_raises():
    def handler(request):
        body = json.loads(request.content)
        if body["method"] == "tools/call":
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "result": {
                "isError": True, "content": [{"type": "text", "text": "activity not found"}]}})
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": body.get("id"), "result": {}})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            with pytest.raises(McpError, match="activity not found"):
                await FortyGuardMcp(http, "k", endpoint="https://mcp.test/mcp").heatmap_read("abc")

    asyncio.run(run())


def test_delta_format_never_repeats_ticks():
    from app.reports.charts import signed_delta_format
    fmt = signed_delta_format(-0.08, 0.06, "F")  # the live Phoenix 12→15 July change
    ticks = [-0.075, -0.05, -0.025, 0.0, 0.025, 0.05]
    assert len({fmt(t) for t in ticks}) == len(ticks)
    assert signed_delta_format(-3, 3, "C")(1.26) == "+1.3"
