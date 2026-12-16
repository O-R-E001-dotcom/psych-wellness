"""Run the durable job worker.

Usage (from backend/):
    python scripts/run_worker.py

Runs continuously, reclaiming stale jobs and executing queued ones. Safe to run
multiple instances; claims are protected by FOR UPDATE SKIP LOCKED.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))

from core.outbox import cleanup_finished_jobs, reclaim_stale_jobs, run_once

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("soulsync.worker")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--poll-seconds", type=float, default=2.0)
    parser.add_argument("--batch-size", type=int, default=20)
    args = parser.parse_args(argv)

    logger.info("Worker started (poll=%ss, batch=%s)", args.poll_seconds, args.batch_size)
    stale_every = max(5, int(60 / max(0.5, args.poll_seconds))) - 1
    ticks = 0
    try:
        while True:
            result = run_once(args.batch_size)
            if result["claimed"]:
                logger.info("Job batch: %s", result)
            if ticks % stale_every == 0:
                reclaimed = reclaim_stale_jobs()
                if reclaimed:
                    logger.warning("Reclaimed %s stale jobs", reclaimed)
            if ticks % (stale_every * 10) == 0:
                removed = cleanup_finished_jobs()
                if removed:
                    logger.info("Cleaned %s finished job rows", removed)
            ticks += 1
            time.sleep(args.poll_seconds)
    except KeyboardInterrupt:
        logger.info("Worker stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
