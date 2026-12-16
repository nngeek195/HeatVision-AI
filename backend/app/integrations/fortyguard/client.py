"""Async client for the FortyGuard Temperature API.

A non-blocking port of the official quickstart client
(github.com/FortyGuard-Tech/temperature-api-quickstart, `fortyguard/client.py`):
same endpoints, payloads, `api-key` header, and submit → poll semantics.
Differences: async HTTPX instead of blocking `requests`, and bounded retries for
HTTP 429 / 5xx, which the docs list as rate-limit and server errors.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

log = logging.getLogger(__name__)

TERMINAL_SUCCESS = {"succeeded", "completed"}   # matched case-insensitively
TERMINAL_FAILURE = {"failed", "error"}
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class FortyGuardError(Exception):
    """Any error returned by the FortyGuard API."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class FortyGuardRejected(FortyGuardError):
    """The API refused the submission (4xx). Documented as not charged."""


class TaskFailed(FortyGuardError):
    """The asynchronous task finished with a failure status. Failed tasks are free."""


class TaskTimeout(FortyGuardError):
    """We stopped waiting; the task may still finish later (activity id is kept)."""


class ActivityNotReady(FortyGuardError):
    """Status endpoint returned 404 — normal for a short time after submission."""


class FortyGuardClient:
    def __init__(
        self,
        http: httpx.AsyncClient,
        api_key: str,
        base_url: str = "https://api.fortyguard.com",
        *,
        max_retries: int = 3,
        backoff_s: float = 2.0,
    ) -> None:
        self._http = http
        self._api_key = api_key
        self._base = base_url.rstrip("/")
        self._max_retries = max_retries
        self._backoff_s = backoff_s

    @property
    def _headers(self) -> dict[str, str]:
        return {"api-key": self._api_key, "Content-Type": "application/json"}

    async def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        """Send a request, retrying transient failures (429/5xx, network errors)."""
        url = f"{self._base}{path}"
        for attempt in range(self._max_retries + 1):
            try:
                resp = await self._http.request(method, url, headers=self._headers, **kwargs)
            except httpx.TransportError as exc:
                if attempt == self._max_retries:
                    raise FortyGuardError(f"{method} {path}: network error ({type(exc).__name__})") from exc
                await asyncio.sleep(self._backoff_s * 2**attempt)
                continue
            if resp.status_code in RETRYABLE_STATUS and attempt < self._max_retries:
                delay = _retry_after(resp) or self._backoff_s * 2**attempt
                log.warning("FortyGuard %s %s -> %s, retrying in %.1fs", method, path,
                            resp.status_code, delay)
                await asyncio.sleep(delay)
                continue
            return resp
        raise AssertionError("unreachable")

    # ---------------------------------------------------------------- tasks

    async def submit(self, path: str, payload: dict) -> str:
        """POST an analysis request and return its activity_id."""
        resp = await self._request("POST", path, json=payload)
        body = _json(resp)
        if 400 <= resp.status_code < 500:
            raise FortyGuardRejected(_message(body, resp), resp.status_code)
        if not resp.is_success:
            raise FortyGuardError(_message(body, resp), resp.status_code)
        if isinstance(body, dict) and body.get("error"):
            raise FortyGuardRejected(body.get("message", "Submission failed"), resp.status_code)
        try:
            return body["data"]["activity_id"]
        except (KeyError, TypeError) as exc:
            raise FortyGuardError("Unexpected submission response shape") from exc

    async def get_status(self, activity_id: str) -> dict:
        """Raw `data` object of `GET /v1/status/{activity_id}`."""
        resp = await self._request("GET", f"/v1/status/{activity_id}")
        if resp.status_code == 404:
            raise ActivityNotReady(f"Activity {activity_id} not visible yet", 404)
        body = _json(resp)
        if not resp.is_success:
            raise FortyGuardError(_message(body, resp), resp.status_code)
        if isinstance(body, dict) and body.get("error"):
            raise FortyGuardError(body.get("message", "Status lookup failed"), resp.status_code)
        return body["data"]

    async def wait_for(
        self, activity_id: str, *, poll_interval: float = 3.0, timeout: float = 600.0
    ) -> dict:
        """Poll until the task terminates; return its `result` payload."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        while True:
            try:
                data = await self.get_status(activity_id)
            except ActivityNotReady:
                data = None
            if data is not None:
                status = str(data.get("status", "")).lower()
                if status in TERMINAL_SUCCESS:
                    return data.get("result", data)
                if status in TERMINAL_FAILURE:
                    raise TaskFailed(
                        f"Activity {activity_id} failed: {data.get('message') or status}"
                    )
            if loop.time() >= deadline:
                raise TaskTimeout(f"Activity {activity_id} still running after {timeout:.0f}s")
            await asyncio.sleep(poll_interval)

    # -------------------------------------------------------------- credits

    async def fetch_usage(self) -> dict:
        """`POST /v1/system/fetch-api-key-usage` — plan and credit summary."""
        resp = await self._request(
            "POST", "/v1/system/fetch-api-key-usage", json={"api_key": self._api_key}
        )
        body = _json(resp)
        if not resp.is_success:
            raise FortyGuardError(_message(body, resp), resp.status_code)
        return body


def _json(resp: httpx.Response) -> Any:
    try:
        return resp.json()
    except ValueError:
        return None


def _message(body: Any, resp: httpx.Response) -> str:
    if isinstance(body, dict):
        msg = body.get("message") or body.get("detail") or body.get("error")
        if msg:
            return f"HTTP {resp.status_code}: {str(msg)[:300]}"
    return f"HTTP {resp.status_code}: {resp.text[:300]}"


def _retry_after(resp: httpx.Response) -> float | None:
    value = resp.headers.get("Retry-After")
    try:
        return min(float(value), 60.0) if value else None
    except ValueError:
        return None
