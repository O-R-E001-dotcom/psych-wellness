# Supabase setup

For the step-by-step production apply/verification runbook, see
[`docs/SUPABASE_APPLY.md`](../docs/SUPABASE_APPLY.md).

## Apply the schema

With the Supabase CLI linked to your project:

```bash
supabase db push
supabase db seed
```

Or paste `migrations/0001_init.sql`, `migrations/0002_credibility.sql`,
`migrations/0003_role_guard.sql`, `migrations/0004_share_code_hash.sql`,
`migrations/0005_profile_update_grant.sql`, `migrations/0006_jobs_outbox.sql`, `migrations/0007_job_cleanup.sql` and
`seed.sql` into the Supabase SQL editor, in that order.

`0002_credibility.sql` adds conversation memory (`user_preferences`,
`memory_summaries`), clinical data (`assessments`, `care_plans`,
`module_progress`), the clinician workflow (`clinician_links`, `referrals`,
`reports`), analytics (`analytics_events`, `nps_responses`), `profiles.role` and
chat metadata columns. Reports and analytics reads are service-role only.

`0003_role_guard.sql` is **security-critical**: it prevents an authenticated
user from assigning themselves `admin` or `clinician` by writing `profiles.role`
through the browser's Supabase client. Do not deploy without it. The backend
also binds clinician reports to the email on the share, so a stolen code alone
is not enough for a clinician to open it.

`0004_share_code_hash.sql` stores only a SHA-256 digest of each share code. It
revokes all pre-existing shares on apply because their plaintext codes cannot
be converted — affected users must create new share codes.

`0005_profile_update_grant.sql` restores table-level `UPDATE` on `profiles`
(the column-only grant in `0003` blocked ordinary profile edits). The
`profiles_role_guard` trigger remains the security boundary for `role`.

`0006_jobs_outbox.sql` adds the durable job queue and its RPC functions. It has
no user policies; only the service role can read or write jobs.
`0007_job_cleanup.sql` deletes finished job rows after 7 days.

## Verify RLS

Run the checks in `docs/rls-checks.sql` after creating two test users. User A
must not be able to read, update, or delete User B's rows. Section 11 verifies
that role self-assignment fails while ordinary profile fields remain editable.

## Environment

The backend needs:

- `SUPABASE_URL`
- `SUPABASE_ANON_KEY` — used with the caller's JWT so RLS is enforced
- `SUPABASE_SERVICE_ROLE_KEY` — used only for JWT validation, account deletion,
  and the audited clinician/admin consoles

Never expose the service-role key to the frontend.
