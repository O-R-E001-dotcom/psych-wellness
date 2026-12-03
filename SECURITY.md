# Security policy

## Supported versions

| Version | Supported |
| --- | --- |
| `0.2.x` (current) | ✅ |
| `< 0.2` | ❌ |

## Reporting a vulnerability

Please **do not** open a public issue for a security problem. Email
`security@soulsync.example` with:

- a description of the issue and the affected endpoint/file,
- steps to reproduce,
- the potential impact,
- any suggested mitigation.

You should receive an acknowledgement within 72 hours. We will coordinate a
fix and disclosure timeline with you.

## Credential handling

### What is in this repository

Nothing. `.env`, `.env.*`, model weights, and virtualenvs are gitignored, and
CI fails if any of them become tracked. The only committed `.env` files are
`*.env.example` placeholders with empty values.

### If a real key was ever committed

Rotation is the only reliable remedy — removing a key from `HEAD` does not
remove it from clones, forks, caches, or the GitHub search index.

1. **Rotate first, in the provider console.**
   - Supabase: *Project Settings → API → Rotate* the anon and service-role keys.
     Also rotate any legacy `SUPABASE_KEY` values.
   - Google AI Studio: delete the exposed Gemini API key and issue a new one.
   - Review Supabase Auth webhook/signing secrets if any were shared.
2. **Update secret stores** (local `.env`, CI secrets, hosting platform env
   vars, Docker Compose `env_file`) with the new values.
3. **Only then** remove the old commits. Coordinate with anyone who has a
   clone, because this rewrites history:

   ```bash
   # Example with git-filter-repo (install: pip install git-filter-repo)
   git filter-repo --invert-paths \
     --path backend/.env \
     --path psych-chatbot-frontend/.env \
     --path-glob '*.env'

   git push --force --all
   git push --force --tags
   ```

   The nested `backend` and `frontend` histories were archived before the
   monorepo flattening under
   `C:\Users\HP\Desktop\mywork\_backups\Psych_Wellness_Chatbott_2026-12-02\`.
   Run `git filter-repo` inside each archived repository if those keys must be
   purged from those histories too. **Do not force-push without explicit team
   approval.**
4. **Verify** with `gitleaks detect --source . --config .gitleaks.toml` and by
   asking GitHub Support to expire cached views of the old commits.

### Production requirements

- Inject secrets from a managed secret store; never bake them into images.
- The service-role key must exist only in the backend. The browser receives
  the anon key plus a user JWT, so Row-Level Security is always enforced.
- Restrict Gemini keys by API key restrictions and set spend quotas/alerts.
- Enforce HTTPS, keep `CORS_ORIGINS` to an explicit allowlist, and tighten the
  `Content-Security-Policy` in `psych-chatbot-frontend/nginx.conf` before launch.

## Access control and audit

- Ordinary user reads/writes run through the user-scoped Supabase client so RLS
  applies. The service role is limited to token validation, account deletion,
  and the audited clinician/admin consoles.
- Roles live on `profiles.role` (`user`, `clinician`, `admin`) with bootstrap
  fallbacks in `ADMIN_EMAILS` / `CLINICIAN_EMAILS`.
- Every sensitive access writes to `audit_logs`, which has no user-facing RLS
  policy: account export/delete, clinician report reads, share create/revoke,
  referral creation, admin reads/writes, and suspected prompt injection.
- Clinician sharing is opt-in, scoped, expiring and revocable. Raw chat messages
  cannot be shared — only a generated summary, screenings and mood trend.
- See [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md) and
  [`docs/INCIDENT_RESPONSE.md`](docs/INCIDENT_RESPONSE.md).

## Safety and data

Crisis detection is a conservative keyword first line, not a clinical safety
system. All flagged messages are written to `safety_events` for human review.
Before any public pilot, complete the clinical evaluation and keep a documented
on-call review process.
