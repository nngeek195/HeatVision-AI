"""Credit budget guard and ledger.

This key holds a one-time allowance of FortyGuard credits, so every live call
goes through `reserve()`, which enforces three limits before anything is spent:

1. Daily cap (optional; off unless `credit_daily_cap` is set): the estimated credits of
   today's (UTC) live calls, including in-flight ones, may not exceed it.
2. Reserve floor: the remaining balance (from FortyGuard's own usage endpoint,
   minus our in-flight reservations) must stay above `credit_min_reserve`.
3. Fail closed: if the balance cannot be verified, nothing is spent.

Each reservation is a `credit_ledger` row whose status follows the task:
reserved -> submitted -> completed | failed | rejected.
FortyGuard charges only for completed tasks; failed and rejected ones are free.
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, time as dtime, timezone
from typing import Any

from app.config import Settings
from app.integrations.fortyguard.client import FortyGuardClient, FortyGuardError
from app.storage.supabase import SupabaseStore

COUNTED_STATUSES = ("reserved", "submitted", "completed")


class BudgetExceeded(Exception):
    """A live call was refused to protect the credit balance."""

    def __init__(self, reason: str, code: str) -> None:
        super().__init__(reason)
        self.reason = reason
        self.code = code


class CreditGuard:
    def __init__(self, store: SupabaseStore, fortyguard: FortyGuardClient, settings: Settings):
        self._store = store
        self._fg = fortyguard
        self._settings = settings
        self._usage: dict[str, Any] | None = None
        self._usage_at = 0.0
        self._inflight: dict[int, int] = {}  # ledger id -> credits of tasks not yet finished
        self.lock = asyncio.Lock()           # serialises check-and-reserve

    @property
    def daily_cap(self) -> int | None:
        return self._settings.credit_daily_cap

    def within_daily_cap(self, spent: int, cost: int) -> bool:
        cap = self._settings.credit_daily_cap
        return cap is None or spent + cost <= cap

    def cost_of(self, endpoint: str) -> int:
        return {
            "/v1/heatmap": self._settings.fortyguard_credits_heatmap,
            "/v1/env_params": self._settings.fortyguard_credits_env_params,
        }[endpoint]

    # ---------------------------------------------------------------- usage

    async def usage(self, *, force: bool = False) -> dict[str, Any]:
        """Plan and balance summary (no subscription ids). Cached for `usage_cache_ttl_s`."""
        fresh = time.monotonic() - self._usage_at < self._settings.usage_cache_ttl_s
        if self._usage is None or force or not fresh:
            raw = await self._fg.fetch_usage()
            plan = raw.get("plan_details") or {}
            credits = raw.get("credit_summary") or {}
            self._usage = {
                "plan_type": plan.get("plan_type"),
                "cycle_type": plan.get("cycle_type"),
                "active": plan.get("active"),
                "credits_reset_date": plan.get("credits_reset_date"),
                "total_available_credits": credits.get("total_available_credits"),
                "credits_used": credits.get("total_credits_used"),
                "credits_remaining": credits.get("total_remaining_credits"),
                "credits_by_product": raw.get("credits_by_product"),
                "fetched_at": datetime.now(timezone.utc).isoformat(),
            }
            self._usage_at = time.monotonic()
        return self._usage

    def invalidate_usage(self) -> None:
        self._usage_at = 0.0

    async def spent_today(self) -> int:
        midnight = datetime.combine(datetime.now(timezone.utc).date(), dtime.min, tzinfo=timezone.utc)
        rows = await self._store.select("credit_ledger", {
            "select": "credits_estimated",
            "created_at": f"gte.{midnight.isoformat()}",
            "status": f"in.({','.join(COUNTED_STATUSES)})",
        })
        return sum(r["credits_estimated"] for r in rows)

    async def summary(self) -> dict[str, Any]:
        usage = await self.usage()
        return {
            **usage,
            "daily_cap": self._settings.credit_daily_cap,
            "spent_today_estimated": await self.spent_today(),
            "reserve_floor": self._settings.credit_min_reserve,
            "inflight_reserved": sum(self._inflight.values()),
        }

    # ---------------------------------------------------------- reservation

    async def reserve(self, endpoint: str) -> tuple[int, int]:
        """Check all limits and write a `reserved` ledger row.

        Returns (ledger_id, credits). Raises BudgetExceeded. Call while holding `lock`.
        """
        cost = self.cost_of(endpoint)
        spent = await self.spent_today()
        if not self.within_daily_cap(spent, cost):
            raise BudgetExceeded(
                f"Daily credit cap reached ({spent:,} of {self._settings.credit_daily_cap:,} "
                f"credits used today, UTC). New data can be generated tomorrow; cached "
                f"results are still available.",
                "daily_cap",
            )
        try:
            usage = await self.usage()
        except FortyGuardError as exc:
            raise BudgetExceeded(
                "Could not verify the FortyGuard credit balance, so no new data was requested.",
                "balance_unknown",
            ) from exc
        remaining = usage.get("credits_remaining")
        if not isinstance(remaining, (int, float)):
            raise BudgetExceeded("FortyGuard did not report a credit balance.", "balance_unknown")
        projected = remaining - sum(self._inflight.values()) - cost
        if projected < self._settings.credit_min_reserve:
            raise BudgetExceeded(
                "The remaining FortyGuard credit balance is reserved; no new data can be "
                "generated. Cached results are still available.",
                "reserve_floor",
            )
        row = await self._store.insert("credit_ledger", {
            "endpoint": endpoint, "credits_estimated": cost, "status": "reserved",
        })
        self._inflight[row["id"]] = cost
        return row["id"], cost

    async def mark(self, ledger_id: int, status: str, activity_id: str | None = None) -> None:
        values: dict[str, Any] = {"status": status}
        if activity_id:
            values["activity_id"] = activity_id
        await self._store.update("credit_ledger", {"id": f"eq.{ledger_id}"}, values)
        if status in ("failed", "rejected", "completed"):
            self._inflight.pop(ledger_id, None)
        if status == "completed":
            # Charged now: force a fresh usage report before the next reservation.
            self.invalidate_usage()
