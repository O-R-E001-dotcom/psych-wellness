"""Rate limiting for authenticated requests.

``memory`` (default) is per-process and suitable for a single instance.
``redis`` shares a fixed-window counter across instances; it is selected with
``RATE_LIMIT_BACKEND=redis`` and ``REDIS_URL=...``. Both expose the same
``check(key)`` interface and raise a 429 with ``Retry-After`` when exceeded.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException

TOO_MANY = "Too many requests. Please slow down and try again shortly."


class InMemoryRateLimiter:
    def __init__(self, limit: int, window_seconds: int = 60) -> None:
        self.limit = max(1, limit)
        self.window_seconds = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._events[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.limit:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])))
                raise HTTPException(
                    status_code=429,
                    detail=TOO_MANY,
                    headers={"Retry-After": str(retry_after)},
                )
            bucket.append(now)


class RedisRateLimiter:
    """Fixed-window limiter backed by Redis (atomic INCR + EXPIRE)."""

    _SCRIPT = """
    local current = redis.call('INCR', KEYS[1])
    if current == 1 then
        redis.call('EXPIRE', KEYS[1], ARGV[1])
    end
    return current
    """

    def __init__(self, limit: int, url: str, window_seconds: int = 60) -> None:
        try:
            import redis
        except ImportError as exc:  # pragma: no cover - depends on deployment
            raise RuntimeError("redis package is required for RATE_LIMIT_BACKEND=redis") from exc

        self.limit = max(1, limit)
        self.window_seconds = window_seconds
        self._client = redis.Redis.from_url(url, decode_responses=True)
        self._script = self._client.register_script(self._SCRIPT)

    def check(self, key: str) -> None:
        bucket = f"soulsync:rl:{key}:{int(time.time()) // self.window_seconds}"
        current = int(self._script(keys=[bucket], args=[self.window_seconds]))
        if current > self.limit:
            retry_after = max(1, int(self._client.ttl(bucket) or self.window_seconds))
            raise HTTPException(
                status_code=429,
                detail=TOO_MANY,
                headers={"Retry-After": str(retry_after)},
            )


def create_rate_limiter():
    """Build the limiter selected by configuration."""

    from .config import RATE_LIMIT_BACKEND, RATE_LIMIT_PER_MINUTE, REDIS_URL

    if RATE_LIMIT_BACKEND == "redis":
        if not REDIS_URL:
            raise RuntimeError("REDIS_URL is required when RATE_LIMIT_BACKEND=redis")
        return RedisRateLimiter(RATE_LIMIT_PER_MINUTE, REDIS_URL)
    return InMemoryRateLimiter(RATE_LIMIT_PER_MINUTE)
