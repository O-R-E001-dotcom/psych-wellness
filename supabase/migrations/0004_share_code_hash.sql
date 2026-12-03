-- ---------------------------------------------------------------------------
-- SoulSync AI - hash clinician share codes at rest
--
-- 0002 stored the raw share code in clinician_links.code. Anyone with read
-- access to that table (including a leaked backup) could open every subject's
-- report. Store a SHA-256 digest instead; the raw code is shown to the owner
-- once and is only ever compared as a digest.
--
-- Apply after 0003_role_guard.sql.
-- ---------------------------------------------------------------------------

alter table public.clinician_links rename column code to code_hash;

do $$
begin
    if exists (
        select 1 from pg_constraint
        where conname = 'clinician_links_code_key'
          and conrelid = 'public.clinician_links'::regclass
    ) then
        alter table public.clinician_links
            rename constraint clinician_links_code_key to clinician_links_code_hash_key;
    end if;
end $$;

-- Legacy rows contain plaintext values that cannot be converted to digests
-- without the original code. Invalidate them rather than leaving a readable
-- code in the table or a share that silently never works.
update public.clinician_links set status = 'revoked' where status = 'active';

comment on column public.clinician_links.code_hash is
    'SHA-256 of the one-time share code; the raw code is never stored';
