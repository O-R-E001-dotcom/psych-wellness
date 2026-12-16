"""Durable background jobs backed by ``jobs_outbox``.

Critical writes are enqueued before the response is sent. A FastAPI
``BackgroundTasks`` callback executes the job immediately and marks it done; if
the instance dies first, a worker picks up the queued row. Multiple workers are
safe because claiming uses ``FOR UPDATE SKIP LOCKED``.
"""

from __future__ import annotations

import logging
import threading
import uuid
from collections.abc import Callable
from typing import Any

from starlette.concurrency import run_in_threadpool

from .database import (
    get_admin_client,
    record_safety_event,
    save_analytics_event,
    save_assessment,
    save_chat_to_db,
    save_feedback,
)

logger = logging.getLogger(__name__)

HANDLERS: dict[str, Callable[..., Any]] = {
    "save_chat_to_db": save_chat_to_db,
    "record_safety_event": record_safety_event,
    "save_analytics_event": save_analytics_event,
    "save_feedback": save_feedback,
    "save_assessment": save_assessment,
}

_worker_lock = threading.Lock()


def enqueue_job(job_id: str, job_type: str, args: list[Any]) -> bool:
    try:
        get_admin_client().table("jobs_outbox").insert(
            {"id": job_id, "job_type": job_type, "payload": {"args": args}}
        ).execute()
        return True
    except Exception:
        logger.exception("Could not enqueue job %s", job_type)
        return False


def claim_batch(limit: int = 20) -> list[dict[str, Any]]:
    try:
        response = get_admin_client().rpc(
            "claim_jobs", {"p_limit": limit, "p_lease_seconds": 120}
        ).execute()
        return list(response.data or [])
    except Exception:
        logger.exception("Could not claim jobs")
        return []


def finish_job(job_id: str) -> bool:
    try:
        get_admin_client().rpc("finish_job", {"p_id": job_id}).execute()
        return True
    except Exception:
        logger.exception("Could not finish job %s", job_id)
        return False


def retry_job(job_id: str, error: str) -> bool:
    try:
        get_admin_client().rpc("retry_job", {"p_id": job_id, "p_error": error[:1000]}).execute()
        return True
    except Exception:
        logger.exception("Could not schedule retry for job %s", job_id)
        return False


def reclaim_stale_jobs() -> int:
    try:
        response = get_admin_client().rpc("reclaim_stale_jobs", {"p_stale_seconds": 300}).execute()
        return int((response.data or [0])[0]) if response.data else 0
    except Exception:
        logger.exception("Could not reclaim stale jobs")
        return 0


def cleanup_finished_jobs(days: int = 7) -> int:
    """Delete old done/dead rows so payloads are not retained indefinitely."""

    try:
        response = get_admin_client().rpc(
            "cleanup_finished_jobs", {"p_days": days}
        ).execute()
        return int((response.data or [0])[0]) if response.data else 0
    except Exception:
        logger.exception("Could not clean up finished jobs")
        return 0


async def execute_job(
    job_id: str, job_type: str, args: list[Any], handler: Callable[..., Any] | None = None
) -> None:
    """Fast-path execution used by API background tasks."""

    handler = handler or HANDLERS.get(job_type)
    if handler is None:
        retry_job(job_id, f"unknown job type: {job_type}")
        return
    try:
        await run_in_threadpool(handler, *args)
    except Exception as exc:
        logger.exception("Job %s failed", job_type)
        retry_job(job_id, str(exc))
    else:
        finish_job(job_id)


def schedule_job(
    background_tasks: Any,
    job_type: str,
    args: list[Any],
    handler: Callable[..., Any] | None = None,
) -> None:
    """Enqueue a job and attach a fast-path background callback.

    ``handler`` lets callers pass the function from their own module, so tests
    can monkeypatch it. The worker still uses :data:`HANDLERS`.
    """

    job_id = str(uuid.uuid4())
    callback = handler or HANDLERS.get(job_type)
    if callback is None:
        raise ValueError(f"unregistered job type: {job_type}")
    if enqueue_job(job_id, job_type, args):
        background_tasks.add_task(execute_job, job_id, job_type, args, callback)
    else:
        # Keep the write path working if the outbox is unavailable.
        background_tasks.add_task(callback, *args)


def run_once(limit: int = 20) -> dict[str, int]:
    """Claim and execute up to ``limit`` jobs. Returns outcome counts."""

    if not _worker_lock.acquire(blocking=False):
        return {"claimed": 0, "done": 0, "retried": 0, "skipped": 1}
    result = {"claimed": 0, "done": 0, "retried": 0, "skipped": 0}
    try:
        for job in claim_batch(limit):
            result["claimed"] += 1
            job_id = str(job["id"])
            job_type = job.get("job_type")
            handler = HANDLERS.get(job_type)
            if handler is None:
                retry_job(job_id, f"unknown job type: {job_type}")
                result["retried"] += 1
                continue
            args = (job.get("payload") or {}).get("args", [])
            try:
                handler(*args)
            except Exception as exc:
                logger.exception("Worker job %s failed", job_type)
                retry_job(job_id, str(exc))
                result["retried"] += 1
            else:
                finish_job(job_id)
                result["done"] += 1
    finally:
        _worker_lock.release()
    return result
