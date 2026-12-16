-- ---------------------------------------------------------------------------
-- Remove finished job rows so outbox payloads (which can include message text
-- and safety excerpts) are not retained indefinitely. Apply after 0006.
-- ---------------------------------------------------------------------------

create or replace function public.cleanup_finished_jobs(p_days integer default 7)
returns integer
language plpgsql
security definer
set search_path = public
as $$
declare
    removed integer;
begin
    delete from public.jobs_outbox
     where status in ('done', 'dead')
       and updated_at < now() - make_interval(days => greatest(1, p_days));
    get diagnostics removed = row_count;
    return removed;
end;
$$;

grant execute on function public.cleanup_finished_jobs(integer) to service_role;
