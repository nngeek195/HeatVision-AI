"""Claude chat client (Anthropic Messages API via the official `anthropic` SDK).

It exposes the same `chat(messages, tools)` interface as `QwenClient`, so the assistant's
tool loop is provider-neutral. The loop speaks the OpenAI chat shape (system / user /
assistant-with-tool_calls / tool messages); this module translates it to the Messages API
shape (top-level `system`, `tool_use` / `tool_result` content blocks) and back.

The raw response content (including thinking blocks) is returned under `_provider_content`
and replayed unchanged on the next step of the tool loop, as the Messages API requires.
The API key stays on the server.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import anthropic

from app.integrations.qwen import QwenError

log = logging.getLogger(__name__)

_FINISH = {"tool_use": "tool_calls", "end_turn": "stop", "max_tokens": "length",
           "stop_sequence": "stop", "refusal": "refusal", "pause_turn": "stop"}
REFUSAL_REPLY = "Sorry, I can't help with that request. I can answer questions about urban temperatures and maps."


def to_claude_tools(tools: list[dict]) -> list[dict]:
    """OpenAI `{"type": "function", "function": {...}}` definitions -> Messages API tools."""
    out = []
    for t in tools:
        fn = t.get("function", t)
        out.append({"name": fn["name"], "description": fn.get("description", ""),
                    "input_schema": fn.get("parameters") or {"type": "object", "properties": {}}})
    return out


def to_claude_messages(messages: list[dict]) -> tuple[str, list[dict]]:
    """Split OpenAI-shaped messages into (system text, Messages API messages)."""
    system: list[str] = []
    out: list[dict] = []
    for m in messages:
        role = m.get("role")
        if role == "system":
            system.append(str(m.get("content") or ""))
        elif role == "user":
            out.append({"role": "user", "content": str(m.get("content") or "")})
        elif role == "assistant":
            if m.get("_provider_content"):
                content = m["_provider_content"]
            else:
                content = []
                if m.get("content"):
                    content.append({"type": "text", "text": str(m["content"])})
                for call in m.get("tool_calls") or []:
                    fn = call.get("function", {})
                    try:
                        args = json.loads(fn.get("arguments") or "{}")
                    except ValueError:
                        args = {}
                    content.append({"type": "tool_use", "id": call.get("id"), "name": fn.get("name"), "input": args})
                if not content:
                    continue
            out.append({"role": "assistant", "content": content})
        elif role == "tool":
            block = {"type": "tool_result", "tool_use_id": m.get("tool_call_id"), "content": str(m.get("content") or "")}
            # All results for one assistant turn go back in a single user message.
            if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list) \
                    and all(b.get("type") == "tool_result" for b in out[-1]["content"]):
                out[-1]["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
    return "\n\n".join(s for s in system if s), out


class ClaudeClient:
    def __init__(self, api_key: str, model: str = "claude-opus-5-5", effort: str = "medium",
                 sdk: Any | None = None) -> None:
        self._sdk = sdk or anthropic.AsyncAnthropic(api_key=api_key, timeout=90.0, max_retries=2)
        self.model = model
        self.effort = effort

    async def chat(self, messages: list[dict], tools: list[dict] | None = None, *,
                   max_tokens: int = 16000, temperature: float | None = None) -> dict[str, Any]:
        """One step. Returns {"message": {...}, "finish_reason": str, "usage": {...}} like QwenClient.

        `temperature` is accepted for interface compatibility but not sent: current Claude
        models reject sampling parameters.
        """
        del temperature
        system, msgs = to_claude_messages(messages)
        kwargs: dict[str, Any] = {
            "model": self.model, "max_tokens": max_tokens, "messages": msgs,
            "output_config": {"effort": self.effort},
            # On a safety decline, the API re-runs the request on a fallback model in the same call.
            "betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default",
        }
        if system:
            kwargs["system"] = system
        if tools:
            kwargs["tools"] = to_claude_tools(tools)
            kwargs["tool_choice"] = {"type": "auto"}
        try:
            resp = await self._sdk.beta.messages.create(**kwargs)
        except anthropic.APIConnectionError as exc:
            raise QwenError(f"AI service unreachable ({type(exc).__name__})") from exc
        except anthropic.APIStatusError as exc:
            raise QwenError(f"AI service error (HTTP {exc.status_code}) {str(exc.message)[:200]}") from exc

        text = "".join(b.text for b in resp.content if b.type == "text")
        calls = [{"id": b.id, "type": "function",
                  "function": {"name": b.name, "arguments": json.dumps(b.input)}}
                 for b in resp.content if b.type == "tool_use"]
        if resp.stop_reason == "refusal":
            log.info("Claude declined a request (category=%s)", getattr(resp.stop_details, "category", None))
            text, calls = text or REFUSAL_REPLY, []
        message: dict[str, Any] = {"role": "assistant", "content": text}
        if calls:
            message["tool_calls"] = calls
            message["_provider_content"] = [b.to_dict() for b in resp.content]
        usage = resp.usage
        tokens = (usage.input_tokens or 0) + (usage.output_tokens or 0)
        return {"message": message, "finish_reason": _FINISH.get(resp.stop_reason or "", resp.stop_reason),
                "usage": {"prompt_tokens": usage.input_tokens, "completion_tokens": usage.output_tokens,
                          "total_tokens": tokens}}
