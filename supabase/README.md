# Supabase setup

## Apply the schema

With the Supabase CLI linked to your project:

```bash
supabase db push
supabase db seed
```

Or paste `migrations/0001_init.sql` and `seed.sql` into the Supabase SQL editor.

## Verify RLS

Run the checks in `docs/rls-checks.sql` after creating two test users. User A
must not be able to read, update, or delete User B's rows.

## Environment

The backend needs:

- `SUPABASE_URL`
- `SUPABASE_ANON_KEY` — used with the caller's JWT so RLS is enforced
- `SUPABASE_SERVICE_ROLE_KEY` — used only for JWT validation and account deletion

Never expose the service-role key to the frontend.
