"""Daily generative-model spend guard.

Costs are estimates derived from character counts and the configured token
prices. They are not provider invoices. A limit of 0 disables the guard; when a
limit is set, exceeding it swaps LLM replies for the safe static fallback
instead of failing user requests. Crisis detection is unaffected because it runs
locally and never calls a paid provider.
"""

from __future__ import annotations

import logging
import math
import threading
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException

from .config import (
    GEMINI_DAILY_SPEND_USD,
    INPUT_PRICE_PER_1K_USD,
    OUTPUT_PRICE_PER_1K_USD,
    SPEND_ALERT_RATIO,
)

logger = logging.getLogger(__name__)


class SpendGuard:
    def __init__(
        self,
        daily_limit: float = GEMINI_DAILY_SPEND_USD,
        input_price: float = INPUT_PRICE_PER_1K_USD,
        output_price: float = OUTPUT_PRICE_PER_1K_USD,
        alert_ratio: float = SPEND_ALERT_RATIO,
    ) -> None:
        self.daily_limit = max(0.0, daily_limit)
        self.input_price = input_price
        self.output_price = output_price
        self.alert_ratio = alert_ratio
        self._spend: dict[str, float] = {}
        self._alerted: set[str] = set()
        self._lock = threading.Lock()

    @staticmethod
    def _today() -> str:
        return datetime.now(UTC).date().isoformat()

    @staticmethod
    def _tokens(chars: int) -> int:
        return max(0, math.ceil(chars / 4))

    def check(self) -> None:
        """Raise 503 when today's estimated spend has reached the cap."""

        if self.daily_limit <= 0:
            return
        with self._lock:
            spent = self._spend.get(self._today(), 0.0)
        if spent >= self.daily_limit:
            logger.warning("Gemini daily spend cap reached; using fallback replies")
            raise HTTPException(
                status_code=503,
                detail="The AI assistant is temporarily unavailable. Crisis support is still available.",
            )

    def record(self, input_chars: int, output_chars: int) -> None:
        if self.daily_limit <= 0:
            return
        cost = (
            self._tokens(input_chars) / 1000 * self.input_price
            + self._tokens(output_chars) / 1000 * self.output_price
        )
        day = self._today()
        with self._lock:
            self._spend[day] = self._spend.get(day, 0.0) + cost
            spent = self._spend[day]
            if spent >= self.daily_limit * self.alert_ratio and day not in self._alerted:
                self._alerted.add(day)
                logger.warning("Gemini spend alert: estimated $%.4f of $%.4f today", spent, self.daily_limit)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "dailyLimitUsd": self.daily_limit or None,
                "estimatedSpendUsd": round(self._spend.get(self._today(), 0.0), 4),
            }


spend_guard = SpendGuard()
