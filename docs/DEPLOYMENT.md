# Deployment

Two isolated environments run the same images with different secrets and
hostnames: **staging** and **production**. Nothing is shared: separate Supabase
projects, separate API keys, separate encryption keys and separate TLS
certificates.

## Topology

```
Internet
  │  TLS (443)
  ▼
edge (nginx, deploy/nginx/nginx.conf)
  ├── /            → frontend (nginx-unprivileged, static SPA)
  └── /api, /chat  → backend (uvicorn, FastAPI)
                        ├── Supabase (Postgres + Auth, RLS)
                        ├── Gemini (primary)  ── fallback ──▶ OpenAI
                        └── local emotion model
```

A `worker` container runs `scripts/run_worker.py` alongside the API and drains
`jobs_outbox` with `FOR UPDATE SKIP LOCKED`. Run one worker per deployment.

Only `edge` publishes host ports. Backend, frontend and worker are reachable
only on the internal Docker network.

## 1. Build inputs

Vite inlines `VITE_*` at build time, so they are **build args**, not runtime
environment variables:

| Arg | Notes |
| --- | --- |
| `VITE_SUPABASE_URL` | Public project URL |
| `VITE_SUPABASE_ANON_KEY` | Public anon key |
| `VITE_BACKEND_URL` | Public API origin (`https://app.example.com`) |

Server secrets live only in `backend/.env.<environment>` and are injected at
runtime. They are never baked into an image.

## 2. Provision infrastructure

```bash
cd deploy/terraform
cp terraform.tfvars.example staging.tfvars
terraform init
terraform plan  -var-file=staging.tfvars
terraform apply -var-file=staging.tfvars
```

This creates a firewall (22 from your CIDR only, 80/443 public), an Ubuntu
droplet with Docker and unattended upgrades, and optionally a DNS record.

## 3. Issue TLS certificates

```bash
docker run --rm -p 80:80 \
  -v "$PWD/deploy/certs:/etc/letsencrypt" \
  certbot/certbot certonly --standalone \
  -d app.example.com --email ops@example.com --agree-tos --no-eff-email
```

Place `fullchain.pem` and `privkey.pem` in `TLS_CERT_DIR`. Renew with a cron or
systemd timer and `docker compose ... exec edge nginx -s reload`.

## 4. Database

Apply migrations in order against each project:

```bash
supabase link --project-ref <ref>
supabase db push        # applies 0001–0007
supabase db seed
```

For a fresh project you can instead paste `supabase/apply_all.sql` once (it
contains all seven migrations plus the seed). See `docs/SUPABASE_APPLY.md`.
Apply `0003` and `0004` at minimum: they block role self-assignment and hash
share codes. `0006` and `0007` are required by the worker.

Then set roles for staff accounts:

```sql
update public.profiles set role = 'clinician' where id = '<uuid>';
update public.profiles set role = 'admin'      where id = '<uuid>';
```

Roles are also bootstrapped from `ADMIN_EMAILS` / `CLINICIAN_EMAILS`, which is
useful before the first profile row exists.

## 5. Run

```bash
cp deploy/env/production.env.example deploy/env/production.env   # fill in
docker compose --env-file deploy/env/production.env \
  -f docker-compose.prod.yml up -d --build
```

Compose enforces:

- `restart: always`
- healthchecks on edge, backend and frontend, with `depends_on: condition: service_healthy`; the worker depends on a healthy backend
- `no-new-privileges` on the app containers
- non-root images (backend `appuser` uid 10001, frontend `nginx-unprivileged`)

Set in the backend runtime env file before production:

- `GEMINI_DAILY_SPEND_USD` — estimated daily LLM cap (`0` disables it)
- `RATE_LIMIT_BACKEND=redis` and `REDIS_URL` **only** when running multiple backend instances
- `ADMIN_EMAILS` — at least one reviewer, or `production_guardrails()` will warn at startup

Check the worker after startup:

```bash
docker compose --env-file deploy/env/production.env \
  -f docker-compose.prod.yml logs -f worker
```

## 6. Smoke test

Run these against the deployed origin before announcing a release:

```bash
curl -fsS https://app.example.com/health
curl -fsS https://app.example.com/ready
curl -fsS -o /dev/null -w '%{http_code}\n' https://app.example.com/
curl -sS -o /dev/null -w '%{http_code}\n' -X POST https://app.example.com/chat \
  -H 'Content-Type: application/json' -d '{"message":"hi"}'   # expect 401

# SSE must arrive incrementally, not in one buffered blob
curl -N -X POST https://app.example.com/api/v1/chat/stream \
  -H "Authorization: Bearer $USER_JWT" -H 'Content-Type: application/json' \
  -d '{"message":"hello","locale":"pcm"}'
```

Then in the browser: sign in, send a message (tokens should appear
progressively), trigger a crisis phrase and confirm the localized resource
modal, switch language, take a PHQ-9, and open the admin console with an admin
account. Check `/api/v1/admin/model-quality` for provider mix and latency and
`/api/v1/admin/observability` for request metrics and estimated spend. Confirm
worker progress in its logs and that `jobs_outbox` has no growing backlog.

## 7. Rollback

Images are tagged by build; redeploy the previous commit:

```bash
git checkout <previous-tag>
docker compose --env-file deploy/env/production.env \
  -f docker-compose.prod.yml up -d --build
```

Migrations are additive (no destructive `drop`), so a code rollback does not
require a schema rollback.

## 8. Environment separation

| Concern | Staging | Production |
| --- | --- | --- |
| Supabase project | `soulsync-staging` | `soulsync-prod` |
| `ENVIRONMENT` | `staging` | `production` |
| Domain | `staging.example.com` | `app.example.com` |
| Backups | nightly, 7-day retention | nightly, 35-day retention + offsite |
| Admin access | team | on-call only |

`ENVIRONMENT=production` makes the backend log production guardrail warnings
(missing `ADMIN_EMAILS`, non-HTTPS CORS origins, identical primary/fallback
provider).
