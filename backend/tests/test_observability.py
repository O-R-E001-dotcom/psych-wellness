from __future__ import annotations

import sys
import types

import pytest
from fastapi import HTTPException

from core.metrics import Metrics
from core.rate_limit import RedisRateLimiter
from core.spend import SpendGuard


def test_metrics_snapshot_counts_and_latencies():
    registry = Metrics()
    registry.increment("chat.requests")
    registry.increment("chat.requests", 2)
    registry.observe_latency("http.request_ms", 10)
    registry.observe_latency("http.request_ms", 20)

    snapshot = registry.snapshot()
    assert snapshot["counters"]["chat.requests"] == 3
    assert snapshot["latencies"]["http.request_ms"] == {
        "count": 2,
        "average_ms": 15.0,
        "max_ms": 20,
    }


def test_spend_guard_disabled_by_zero_limit():
    guard = SpendGuard(daily_limit=0)
    guard.check()
    guard.record(100_000, 100_000)
    assert guard.snapshot()["dailyLimitUsd"] is None


def test_spend_guard_blocks_after_estimated_budget_is_exceeded():
    guard = SpendGuard(daily_limit=0.01, input_price=1.0, output_price=1.0)
    guard.check()
    guard.record(10_000, 10_000)  # ~$5 estimated, well above the cap

    with pytest.raises(HTTPException) as exc:
        guard.check()
    assert exc.value.status_code == 503
    assert guard.snapshot()["estimatedSpendUsd"] > 0


def test_redis_rate_limiter_raises_429_with_retry_after(monkeypatch):
    values = iter([1, 2, 3])

    def fake_script(keys, args):
        return next(values)

    class _Client:
        def register_script(self, _script):
            return fake_script

        def ttl(self, _key):
            return 30

    class _Redis:
        @staticmethod
        def from_url(_url, **_kwargs):
            return _Client()

    fake_module = types.ModuleType("redis")
    fake_module.Redis = _Redis
    monkeypatch.setitem(sys.modules, "redis", fake_module)

    limiter = RedisRateLimiter(limit=2, url="redis://localhost", window_seconds=60)
    limiter.check("user-1")
    limiter.check("user-1")

    with pytest.raises(HTTPException) as exc:
        limiter.check("user-1")
    assert exc.value.status_code == 429
    assert exc.value.headers["Retry-After"] == "30"
