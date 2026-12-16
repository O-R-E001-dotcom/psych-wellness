from __future__ import annotations

from pathlib import Path

from core import outbox


class _BackgroundTasks:
    def __init__(self) -> None:
        self.tasks: list[tuple] = []

    def add_task(self, func, *args):
        self.tasks.append((func, args))


def test_schedule_job_enqueues_when_outbox_is_available(monkeypatch):
    monkeypatch.setattr(outbox, "enqueue_job", lambda *a: True)
    calls = []
    handler = lambda *args: calls.append(args)
    tasks = _BackgroundTasks()

    outbox.schedule_job(tasks, "custom", [1, 2], handler)

    assert len(tasks.tasks) == 1
    assert tasks.tasks[0][0] is outbox.execute_job
    assert tasks.tasks[0][1][2] == [1, 2]


def test_schedule_job_falls_back_when_enqueue_fails(monkeypatch):
    monkeypatch.setattr(outbox, "enqueue_job", lambda *a: False)
    tasks = _BackgroundTasks()
    handler = lambda *args: None

    outbox.schedule_job(tasks, "custom", [1], handler)

    assert tasks.tasks[0][0] is handler
    assert tasks.tasks[0][1] == (1,)


def test_run_once_finishes_successful_jobs(monkeypatch):
    finished = []
    retried = []
    handled = []
    monkeypatch.setattr(
        outbox,
        "claim_batch",
        lambda limit: [{"id": "job-1", "job_type": "custom", "payload": {"args": [1]}}],
    )
    monkeypatch.setattr(outbox, "finish_job", lambda job_id: finished.append(job_id))
    monkeypatch.setattr(outbox, "retry_job", lambda *a: retried.append(a))
    monkeypatch.setitem(outbox.HANDLERS, "custom", lambda value: handled.append(value))

    result = outbox.run_once()

    assert result == {"claimed": 1, "done": 1, "retried": 0, "skipped": 0}
    assert handled == [1]
    assert finished == ["job-1"]
    assert retried == []


def test_run_once_retries_failed_jobs(monkeypatch):
    retried = []

    def boom(_value):
        raise RuntimeError("database down")

    monkeypatch.setattr(
        outbox,
        "claim_batch",
        lambda limit: [{"id": "job-2", "job_type": "custom", "payload": {"args": [1]}}],
    )
    monkeypatch.setattr(outbox, "finish_job", lambda job_id: None)
    monkeypatch.setattr(outbox, "retry_job", lambda *a: retried.append(a))
    monkeypatch.setitem(outbox.HANDLERS, "custom", boom)

    result = outbox.run_once()

    assert result["retried"] == 1
    assert retried and "database down" in retried[0][1]


def test_outbox_migration_is_service_role_only(project_root: Path):
    sql = (project_root / "supabase" / "migrations" / "0006_jobs_outbox.sql").read_text(
        encoding="utf-8"
    )
    assert "alter table public.jobs_outbox enable row level security" in sql
    assert "for update skip locked" in sql
    assert "revoke all on public.jobs_outbox from anon, authenticated" in sql
    assert not any(
        line.strip().startswith("create policy") for line in sql.splitlines()
    )
    assert "grant execute on function public.claim_jobs" in sql
    cleanup = (project_root / "supabase" / "migrations" / "0007_job_cleanup.sql").read_text(
        encoding="utf-8"
    )
    assert "cleanup_finished_jobs" in cleanup
