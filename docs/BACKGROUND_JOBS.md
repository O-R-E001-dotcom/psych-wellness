# Durable background jobs

Fast-path `BackgroundTasks` finish most writes immediately after a response. If
the instance dies mid-task, that write is lost. Critical writes are therefore
also inserted into `public.jobs_outbox` before the response is sent; a worker
picks up anything still queued.

## Covered jobs

- `save_chat_to_db`
- `record_safety_event`
- `save_analytics_event`
- `save_feedback`
- `save_assessment`

Memory-summary rolling remains a fast-path-only task (best effort).

## How it works

1. `schedule_job()` inserts a row with a known UUID and attaches a background
   callback that executes the same handler and calls `finish_job`.
2. If the process dies first, the row stays `queued`.
3. `scripts/run_worker.py` claims rows with `FOR UPDATE SKIP LOCKED`, so any
   number of workers can run without double-processing.
4. Failures call `retry_job`: exponential backoff from 60 s, up to 5 attempts,
   then the row becomes `dead` with `last_error` recorded.
5. Rows left `running` by a dead worker are reclaimed after 300 s.

The outbox table, RPC functions and grants live in
`supabase/migrations/0006_jobs_outbox.sql`, with cleanup in
`supabase/migrations/0007_job_cleanup.sql`. There are **no user RLS policies** —
only the service role can access jobs. Finished or dead rows older than 7 days
are deleted by the worker so job payloads (which can include message text) are
not retained indefinitely.

## Running the worker

Compose includes a `worker` service in both `docker-compose.yml` and
`docker-compose.prod.yml`:

```bash
docker compose --env-file .env up -d --build
docker compose --env-file .env logs -f worker
```

To run it directly from `backend/`:

```bash
python scripts/run_worker.py --poll-seconds 2 --batch-size 20
```

Run at least one worker wherever the API runs. Multiple workers are safe.

## Monitoring

- Query stuck jobs:

  ```sql
  select job_type, status, attempts, last_error, created_at
  from public.jobs_outbox
  where status in ('queued', 'dead')
  order by created_at;
  ```

- `dead` rows indicate a persistent bug or unavailable dependency; investigate
  rather than blindly requeueing.
- A growing `queued` backlog means no worker is running or the database is slow.
- Jobs are internal metadata only. Never put message bodies into `payload`
  beyond what the existing handler already persists.

## Applying the migration

Apply `0006_jobs_outbox.sql` after `0005_profile_update_grant.sql` (see
`docs/SUPABASE_APPLY.md`). The API keeps working without the migration — it
falls back to plain `BackgroundTasks` if enqueueing fails — but durability is
lost until the table and RPC functions exist.
