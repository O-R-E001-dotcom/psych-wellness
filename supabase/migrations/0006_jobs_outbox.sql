-- ---------------------------------------------------------------------------
-- Durable background jobs.
--
-- Fast-path background tasks execute immediately after the response; if the
-- instance dies first the work is lost. Every critical write is also inserted
-- here with a known id. A worker claims queued rows with FOR UPDATE SKIP LOCKED
-- so multiple instances can run safely, and retries with exponential backoff.
-- Apply after 0005_profile_update_grant.sql.
-- ---------------------------------------------------------------------------

create table if not exists public.jobs_outbox (
    id uuid primary key default gen_random_uuid(),
    job_type text not null,
    payload jsonb not null,
    attempts integer not null default 0,
    max_attempts integer not null default 5,
    status text not null default 'queued'
        check (status in ('queued', 'running', 'done', 'dead')),
    next_run_at timestamptz not null default now(),
    last_error text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists jobs_outbox_claim_idx
    on public.jobs_outbox (status, next_run_at, created_at);

alter table public.jobs_outbox enable row level security;
-- Intentionally no user policies. Only the service role may read or write.
revoke all on public.jobs_outbox from anon, authenticated;

create or replace function public.claim_jobs(
    p_limit integer default 20,
    p_lease_seconds integer default 60
)
returns setof public.jobs_outbox
language plpgsql
security definer
set search_path = public
as $$
begin
    return query
        update public.jobs_outbox as j
           set status = 'running', updated_at = now()
         where j.id in (
             select id
               from public.jobs_outbox
              where status = 'queued' and next_run_at <= now()
              order by created_at
                for update skip locked
              limit greatest(1, p_limit)
         )
        returning j.*;
end;
$$;

create or replace function public.finish_job(p_id uuid)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
    update public.jobs_outbox
       set status = 'done', updated_at = now()
     where id = p_id;
end;
$$;

create or replace function public.retry_job(
    p_id uuid,
    p_error text,
    p_delay_seconds integer default 60
)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
    update public.jobs_outbox
       set status = case when attempts + 1 >= max_attempts then 'dead' else 'queued' end,
           attempts = attempts + 1,
           next_run_at = now() + make_interval(
               secs => p_delay_seconds * power(2, least(attempts, 6))::integer
           ),
           last_error = left(coalesce(p_error, 'unknown error'), 1000),
           updated_at = now()
     where id = p_id;
end;
$$;

-- A worker that dies mid-job leaves a 'running' row. Reclaim it after a lease.
create or replace function public.reclaim_stale_jobs(p_stale_seconds integer default 300)
returns integer
language plpgsql
security definer
set search_path = public
as $$
declare
    reclaimed integer;
begin
    update public.jobs_outbox
       set status = 'queued', next_run_at = now(), updated_at = now()
     where status = 'running'
       and updated_at < now() - make_interval(secs => greatest(30, p_stale_seconds));
    get diagnostics reclaimed = row_count;
    return reclaimed;
end;
$$;

grant execute on function public.claim_jobs(integer, integer) to service_role;
grant execute on function public.finish_job(uuid) to service_role;
grant execute on function public.retry_job(uuid, text, integer) to service_role;
grant execute on function public.reclaim_stale_jobs(integer) to service_role;
