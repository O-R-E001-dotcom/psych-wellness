# Applying Supabase migrations (0001 → 0007)

Run against a staging project first. **`0004_share_code_hash.sql` is destructive by design**: it revokes every active clinician share code, because plaintext codes cannot be converted to digests without the original code. Users must generate new codes after it runs.

## 1. Preflight

1. Take a database backup (Dashboard → Project Settings → Database → Backups, or `pg_dump` with the direct connection string).
2. Check what is already applied — `0001` and `0002` are **not** idempotent (`create policy` without `drop policy if exists`), so do not re-run them blindly:

```sql
select version, applied_at
from supabase_migrations.schema_migrations
order by version;

select column_name
from information_schema.columns
where table_schema = 'public' and table_name = 'clinician_links'
order by ordinal_position;

select tgname
from pg_trigger
where tgrelid = 'public.profiles'::regclass and not tgisinternal;
```

- `clinician_links.code` → `0004` not applied.
- `clinician_links.code_hash` → `0004` already applied; skip it.
- `profiles_role_guard` trigger present → `0003` already applied.

## 2A. Apply with the Supabase CLI

```bash
supabase login
supabase link --project-ref <project-ref-from-SUPABASE_URL>
supabase db push        # applies pending migrations
supabase db seed        # crisis resources
supabase db reset       # LOCAL ONLY - never on a hosted project
```

`db push` only works if the project tracks migrations in `supabase_migrations.schema_migrations`. If the schema was applied manually in the SQL editor, use 2B.

## 2B. Apply manually in the Supabase SQL editor

Paste each file **separately, in this order**:

1. `supabase/migrations/0001_init.sql`
2. `supabase/migrations/0002_credibility.sql`
3. `supabase/migrations/0003_role_guard.sql`
4. `supabase/migrations/0004_share_code_hash.sql`
5. `supabase/migrations/0005_profile_update_grant.sql`
6. `supabase/migrations/0006_jobs_outbox.sql`
7. `supabase/migrations/0007_job_cleanup.sql`
8. `supabase/seed.sql`

Stop and investigate on any error. If `0004` reports that column `code` does not exist, it was already applied — skip it.

## 3. Verify RLS

Run the whole of [`rls-checks.sql`](rls-checks.sql) after creating two test users and replacing the two UUID literals at the top.

Expected results:

- Sections 1–9: every query named `... passed` returns `true`; cross-user reads return zero rows; audit logs and reports are inaccessible.
- Section 11 (role escalation): the script first seeds a `profiles` row for User A as a privileged role — without one, an `UPDATE` matches zero rows and the trigger is never evaluated. The `update ... set display_name` must then succeed, while the two commented role statements fail with `role cannot be self-assigned on profile creation` and `role cannot be changed by the caller`. **Uncomment one at a time, run it, then comment it again.**
- Final table list: 18 tables, all with `relrowsecurity = true`.

Confirm the two security migrations took effect:

```sql
select tgname from pg_trigger
where tgrelid = 'public.profiles'::regclass and not tgisinternal;
-- expect profiles_set_updated_at, profiles_role_guard

select column_name from information_schema.columns
where table_schema = 'public' and table_name = 'clinician_links';
-- expect code_hash, not code
```

## 4. Rollback

There are no down migrations. Restore the preflight backup if necessary. Share codes revoked by `0004` cannot be recovered — users must create new ones.

## 5. Post-apply checklist

- [ ] All four migration versions present (or verified by column/trigger checks).
- [ ] `docs/rls-checks.sql` section 11 passes: role self-assignment rejected.
- [ ] Existing clinician shares communicated as revoked; new codes issued.
- [ ] `/health` and `/ready` return 200; readiness requires the local emotion model.
- [ ] Smoke test: chat, journal, clinician report with a new code, admin console.
- [ ] Supabase and Gemini keys rotated if any were ever exposed (see `SECURITY.md`).
