"""ClaudeClient: OpenAI-shaped loop messages <-> Anthropic Messages API (offline, fake SDK)."""

import asyncio
import json
from types import SimpleNamespace as NS

import anthropic
import httpx
import pytest

from app.config import Settings
from app.integrations.claude import REFUSAL_REPLY, ClaudeClient, to_claude_messages, to_claude_tools
from app.integrations.qwen import QwenError


class Block(NS):
    def to_dict(self):
        return dict(vars(self))


def response(content, stop="end_turn", stop_details=None):
    return NS(content=content, stop_reason=stop, stop_details=stop_details,
              usage=NS(input_tokens=100, output_tokens=20))


class FakeSdk:
    def __init__(self, replies):
        self.replies, self.sent = list(replies), []
        self.beta = NS(messages=NS(create=self._create))

    async def _create(self, **kw):
        self.sent.append(kw)
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


TOOLS = [{"type": "function", "function": {"name": "check_area", "description": "d",
                                           "parameters": {"type": "object", "properties": {"x": {"type": "number"}}}}}]


def test_tools_are_translated():
    assert to_claude_tools(TOOLS) == [{"name": "check_area", "description": "d",
                                       "input_schema": {"type": "object", "properties": {"x": {"type": "number"}}}}]


def test_messages_are_translated_and_tool_results_grouped():
    system, msgs = to_claude_messages([
        {"role": "system", "content": "prompt"}, {"role": "system", "content": "ui state"},
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "", "tool_calls": [
            {"id": "a", "function": {"name": "t1", "arguments": '{"x": 1}'}},
            {"id": "b", "function": {"name": "t2", "arguments": "not json"}}]},
        {"role": "tool", "tool_call_id": "a", "content": "r1"},
        {"role": "tool", "tool_call_id": "b", "content": "r2"},
    ])
    assert system == "prompt\n\nui state"
    assert msgs[0] == {"role": "user", "content": "hi"}
    assert msgs[1]["content"] == [{"type": "tool_use", "id": "a", "name": "t1", "input": {"x": 1}},
                                  {"type": "tool_use", "id": "b", "name": "t2", "input": {}}]
    assert msgs[2] == {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "a", "content": "r1"},
                                                   {"type": "tool_result", "tool_use_id": "b", "content": "r2"}]}


def test_raw_provider_content_is_replayed_unchanged():
    raw = [{"type": "thinking", "thinking": "", "signature": "sig"}, {"type": "tool_use", "id": "a", "name": "t", "input": {}}]
    _, msgs = to_claude_messages([{"role": "user", "content": "q"},
                                  {"role": "assistant", "content": "", "tool_calls": [], "_provider_content": raw}])
    assert msgs[1] == {"role": "assistant", "content": raw}


def test_tool_call_round_trip_and_request_shape():
    sdk = FakeSdk([response([Block(type="thinking", thinking="", signature="s"),
                             Block(type="tool_use", id="tu1", name="check_area", input={"x": 2})], stop="tool_use")])
    client = ClaudeClient("k", "claude-opus-5-5", "medium", sdk=sdk)
    out = asyncio.run(client.chat([{"role": "system", "content": "p"}, {"role": "user", "content": "q"}], TOOLS))
    sent = sdk.sent[0]
    assert sent["model"] == "claude-opus-5-5" and sent["system"] == "p"
    assert sent["tool_choice"] == {"type": "auto"} and sent["tools"][0]["name"] == "check_area"
    assert sent["output_config"] == {"effort": "medium"} and sent["fallbacks"] == "default"
    assert "temperature" not in sent and "thinking" not in sent
    assert out["finish_reason"] == "tool_calls" and out["usage"]["total_tokens"] == 120
    call = out["message"]["tool_calls"][0]
    assert call["id"] == "tu1" and json.loads(call["function"]["arguments"]) == {"x": 2}
    assert out["message"]["_provider_content"][0]["signature"] == "s"


def test_final_text_and_no_tools_on_last_step():
    sdk = FakeSdk([response([Block(type="text", text="Hello "), Block(type="text", text="there")])])
    out = asyncio.run(ClaudeClient("k", sdk=sdk).chat([{"role": "user", "content": "q"}], None))
    assert out["message"] == {"role": "assistant", "content": "Hello there"} and out["finish_reason"] == "stop"
    assert "tools" not in sdk.sent[0]


def test_refusal_gets_a_neutral_reply_and_no_tool_calls():
    sdk = FakeSdk([response([Block(type="tool_use", id="x", name="t", input={})], stop="refusal",
                            stop_details=NS(category="cyber"))])
    out = asyncio.run(ClaudeClient("k", sdk=sdk).chat([{"role": "user", "content": "q"}], TOOLS))
    assert out["message"]["content"] == REFUSAL_REPLY and "tool_calls" not in out["message"]


@pytest.mark.parametrize("exc", [
    anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com")),
    anthropic.AuthenticationError("bad key", response=httpx.Response(401, request=httpx.Request("POST", "https://x")),
                                  body=None),
])
def test_sdk_errors_become_ai_service_errors(exc):
    with pytest.raises(QwenError):
        asyncio.run(ClaudeClient("k", sdk=FakeSdk([exc])).chat([{"role": "user", "content": "q"}], None))


def test_provider_selection():
    base = dict(fortyguard_api_key="f", next_public_supabase_url="https://a.supabase.co", supabase_secret_key="s")
    assert Settings(_env_file=None, **base).ai_provider is None
    assert Settings(_env_file=None, **base).missing_required() == ["CLAUDE_API_KEY"]
    qwen = Settings(_env_file=None, qwen_api_base="https://q", qwen_api_key="k", qwen_model_name="m", **base)
    assert qwen.ai_provider == "qwen" and qwen.missing_required() == []
    both = Settings(_env_file=None, claude_api_key="sk-ant-x", qwen_api_key="k", **base)
    assert both.ai_provider == "claude" and both.claude_model == "claude-opus-5-5"
    assert "sk-ant-x" not in repr(both)
