# Backup and disaster recovery

## Targets

| Metric | Target | Notes |
| --- | --- | --- |
| RPO (max data loss) | 15 minutes | Supabase point-in-time recovery (Pro plan) |
| RTO (time to restore service) | 4 hours | Documented restore drill below |
| Backup retention | 35 days | Nightly logical dumps, encrypted |
| Drill cadence | Quarterly | Restore into staging and run the smoke test |

## What is protected

| Asset | Mechanism |
| --- | --- |
| Postgres data (chat, journal, assessments, consents, audit) | Supabase PITR + `deploy/backups/backup.sh` logical dumps |
| Auth users | Included in the Postgres dump (`auth` schema) |
| Application secrets | Secret manager; escrowed recovery codes held by two maintainers |
| Uploaded media | None currently (no object storage) |
| Infrastructure | Terraform in `deploy/terraform` (recreatable) |
| Code | Git remote + tagged releases |

## Nightly logical backup

```bash
SUPABASE_DB_URL="postgresql://postgres:<pw>@db.<ref>.supabase.co:5432/postgres" \
BACKUP_GPG_KEY="ops@example.com" \
S3_BUCKET="s3://soulsync-backups/production" \
BACKUP_RETENTION=35 \
./deploy/backups/backup.sh
```

Schedule it with cron on a trusted host (not the app droplet) and alert if it
exits non-zero. Backups are encrypted with a GPG public key; the private key
lives only on the restore workstation and in sealed escrow.

## Restore procedure

1. **Declare** an incident and name one restore lead (see
   `docs/INCIDENT_RESPONSE.md`).
2. **Freeze writes**: put the edge proxy into maintenance mode
   (`return 503;`) so new rows stop arriving.
3. **Create** a fresh Supabase project.
4. **Restore** the most recent dump:

   ```bash
   gpg --decrypt soulsync-20261203T020000Z.dump.gpg > restore.dump
   pg_restore --dbname "$NEW_DB_URL" --clean --if-exists --no-owner restore.dump
   ```

   Or use PITR in the Supabase dashboard and pick a timestamp before the
   incident.
5. **Verify** row counts and the newest timestamps:

   ```sql
   select 'chat_history' as t, count(*), max(created_at) from public.chat_history
   union all select 'gratitude_journal', count(*), max(created_at) from public.gratitude_journal
   union all select 'assessments', count(*), max(created_at) from public.assessments
   union all select 'audit_logs', count(*), max(created_at) from public.audit_logs;
   ```

6. **Rotate** credentials that may have been exposed (`SUPABASE_SERVICE_ROLE_KEY`,
   `SUPABASE_ANON_KEY`, provider API keys) and update the secret manager.
7. **Repoint** `SUPABASE_URL` / keys and redeploy the backend.
8. **Unfreeze** the edge proxy and run the smoke test in `docs/DEPLOYMENT.md`.
9. **Record** the restore timestamp, data-loss window, and follow-ups.

## Drill checklist

- [ ] Restore last night's dump into the staging project.
- [ ] Confirm `select count(*)` matches production within one day of drift.
- [ ] Run `supabase/README.md` RLS checks with two accounts.
- [ ] Sign in, chat, stream a reply, submit a PHQ-9, open the admin console.
- [ ] Verify audit rows exist for export, clinician report and admin reads.
- [ ] Record elapsed time and compare with the 4-hour RTO.
