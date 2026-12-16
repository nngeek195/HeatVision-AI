"""In-memory sliding-window rate limiter (single backend instance is enough for the demo)."""

from __future__ import annotations

import time
from collections import defaultdict, deque


class RateLimited(Exception):
    def __init__(self, retry_after_s: int) -> None:
        super().__init__(f"Too many new data requests; try again in {retry_after_s} s.")
        self.retry_after_s = retry_after_s


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_s: float) -> None:
        self.limit = limit
        self.window_s = window_s
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check_and_record(self, key: str, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        hits = self._hits[key]
        while hits and now - hits[0] >= self.window_s:
            hits.popleft()
        if len(hits) >= self.limit:
            raise RateLimited(int(self.window_s - (now - hits[0])) + 1)
        hits.append(now)
