"""Small in-process metrics registry.

Counters are deliberately coarse and contain no user content. With multiple
instances each process has its own view; aggregate in the log pipeline until a
metrics backend is added. Never expose these publicly — the admin endpoint is
the only reader.
"""

from __future__ import annotations

import threading
from typing import Any


class Metrics:
    def __init__(self) -> None:
        self._counts: dict[str, int] = {}
        self._latencies: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def increment(self, name: str, value: int = 1) -> None:
        with self._lock:
            self._counts[name] = self._counts.get(name, 0) + value

    def observe_latency(self, name: str, milliseconds: float) -> None:
        with self._lock:
            self._latencies.setdefault(name, []).append(round(milliseconds, 2))

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            counts = dict(self._counts)
            latencies = {
                name: {
                    "count": len(values),
                    "average_ms": round(sum(values) / len(values), 2) if values else None,
                    "max_ms": max(values) if values else None,
                }
                for name, values in self._latencies.items()
            }
        return {"counters": counts, "latencies": latencies}


metrics = Metrics()
