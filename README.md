# SoulSync AI 🇳🇬

A culturally aware, safety-first wellness companion for Nigeria. SoulSync
combines a local emotion classifier with Gemini (and an automatic OpenAI
fallback) to offer gentle, CBT-informed support in **English, Nigerian Pidgin,
Yoruba, Hausa and Igbo** — plus a gratitude journal, validated screening tools,
a personalised care plan and a consent-based clinician workflow.

> **Not a medical service.** SoulSync does not diagnose, prescribe, or provide
> crisis intervention. If you are in immediate danger, call **112** or one of
> the crisis lines in the app.

---

## Contents

- [Architecture](#architecture)
- [Feature map](#feature-map)
- [Repository layout](#repository-layout)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Database & Row-Level Security](#database--row-level-security)
- [API](#api)
- [Testing](#testing)
- [Deployment](#deployment)
- [Security](#security)
- [Clinical safety & licensing](#clinical-safety--licensing)
- [Roadmap](#roadmap)

---

## Architecture

```mermaid
flowchart LR
    U[Browser / PWA] -- "Supabase JWT" --> API[FastAPI backend]
    U -- "anon key + JWT (client SDK)" --> SB[(Supabase Auth & Postgres)]
    API -- "anon key + caller JWT (RLS enforced)" --> SB
    API -- "service role (JWT verify, admin/clinician consoles)" --> SB
    API -- "emotion classification" --> M[Local DistilRoBERTa model]
    API -- "primary" --> G[Google Gemini]
    API -- "fallback" --> O[OpenAI]
    API -- "audit only" --> SA[(safety_events / audit_logs)]
```

**Security boundary:** ordinary reads/writes always use the *user-scoped*
Supabase client (anon key + the caller's JWT), so Postgres RLS is enforced. The
service-role key never leaves the backend and is used for token validation,
account deletion, and the audited clinician/admin consoles only.

**Response pipeline:** crisis keyword check (5 languages) → emotion signal
(locale lexicon for non-English, local model for English) → memory assembly
(rolling summary + preferences + recent turns, token-budgeted) → provider router
(Gemini → OpenAI) → reply, optionally streamed over SSE.

---

## Feature map

| Area | What is implemented |
| --- | --- |
| **Conversation memory** | `core/memory.py` — last N turns, rolling summary (`memory_summaries`), durable preferences (`user_preferences`), a hard token budget, and prompt-injection detection + XML-escaped, delimited user turns. Suspected injections are audited. |
| **Streaming** | `POST /api/v1/chat/stream` emits `meta → delta* → done` (SSE). Frontend consumes it incrementally with a non-streaming fallback. |
| **Provider abstraction** | `core/providers.py` — `LLMProvider` protocol; Gemini primary, OpenAI fallback; automatic failover before the first token. Configure with `LLM_PRIMARY_PROVIDER` / `LLM_FALLBACK_PROVIDER`. |
| **Localization** | `core/i18n.py` + `src/i18n/` — five locales, localised system prompts, crisis messages and contacts; a multilingual emotion lexicon that fronts the English-only classifier for `pcm`/`yo`/`ha`/`ig`; UI dictionary with fallbacks; language picker. |
| **Clinical depth** | `core/clinical.py` — CBT modules (thought record, behavioural activation, 5-4-3-2-1 grounding, sleep hygiene) with evidence notes and contraindications; PHQ-9/GAD-7 screening with licensing metadata, severity bands and a self-harm safety protocol; personalised plans; progress tracking. |
| **Clinician workflow** | Consent-based share codes (`clinician_links`), expiry + revocation, scoped reports, referral requests, clinician dashboard. |
| **Analytics** | `core/analytics.py` — activation, D7/D30 retention, sessions/week, mood improvement, crisis incidents, NPS, cost per active user. Admin dashboard. |
| **Production deployment** | Multi-stage frontend build with `VITE_*` build args, non-root images, healthchecks, `restart: always`, TLS edge proxy with HSTS, staging/production separation, Terraform IaC, encrypted backups + DR runbook. |
| **Security hardening** | CSP and HSTS, Dependabot, pip-audit/npm audit in CI, threat model, incident response plan, audit logs on sensitive-data access. |
| **Admin/safety console** | Crisis review queue, crisis-resource management, model quality (provider mix, confidence, latency, feedback), analytics. |

---

## Repository layout

```
.
├── backend/                      # FastAPI service
│   ├── core/
│   │   ├── agents.py             # Emotion + provider pipeline, streaming, summaries
│   │   ├── analytics.py          # Metric definitions (pure, testable)
│   │   ├── audit.py              # Sensitive-access audit logging
│   │   ├── clinical.py           # CBT modules, PHQ-9/GAD-7, plans, progress
│   │   ├── config.py             # All environment/config access
│   │   ├── database.py           # User-scoped vs service-role Supabase clients
│   │   ├── i18n.py               # Locales, prompts, crisis content
│   │   ├── memory.py             # Memory, token budget, injection defence
│   │   ├── providers.py          # Gemini primary / OpenAI fallback
│   │   ├── rate_limit.py         # In-process per-user limiter
│   │   └── safety.py             # Crisis keywords + localised resources
│   ├── scripts/download_model.py
│   ├── tests/                    # Backend tests
│   ├── Dockerfile
│   └── requirements*.txt
├── psych-chatbot-frontend/       # React 19 + Vite PWA
│   ├── src/features/             # chat, journal, clinical, clinician, admin
│   ├── src/i18n/                 # Provider, hook, dictionaries, locale detection
│   ├── src/legal/                # privacy policy + terms
│   ├── public/                   # manifest, service worker, icon
│   └── Dockerfile + nginx.conf
├── supabase/
│   ├── migrations/0001_init.sql      # Schema, indexes, RLS policies, grants
│   ├── migrations/0002_credibility.sql # Memory, clinical, clinician, analytics
│   ├── migrations/0003_role_guard.sql  # Blocks self-assigned admin/clinician roles
│   ├── migrations/0004_share_code_hash.sql # Hashes clinician share codes
│   ├── migrations/0005_profile_update_grant.sql # Restores profile UPDATE grant
│   ├── migrations/0006_jobs_outbox.sql # Durable retry queue
│   ├── migrations/0007_job_cleanup.sql # Job payload retention limit
│   ├── seed.sql                      # Crisis resources
│   └── README.md
├── deploy/
│   ├── nginx/nginx.conf          # TLS edge reverse proxy (HSTS, SSE-safe)
│   ├── terraform/                # IaC: firewall, droplet, cloud-init
│   ├── backups/backup.sh         # Encrypted logical backups
│   └── env/                      # staging/production env templates
├── docs/
│   ├── DEPLOYMENT.md  BACKUP_DR.md  THREAT_MODEL.md
│   ├── INCIDENT_RESPONSE.md  I18N_REVIEW.md  SECURITY-DEBT.md
│   └── rls-checks.sql
├── .github/workflows/ci.yml      # Lint, tests, build, dependency scan, secrets
└── docker-compose.yml            # Local/production dev stack
    docker-compose.prod.yml       # Edge + app stack for staging/production
```

This is a **single monorepo**. The former nested Git histories are archived
outside the working tree; do not re-add them.

---

## Quick start

### Prerequisites

- Python 3.11+ and Node 22+
- A Supabase project
- A Google AI Studio API key (OpenAI key optional, for fallback)
- Docker Desktop (only for the container path)

### 1. Configure

```bash
cp backend/.env.example backend/.env
cp psych-chatbot-frontend/.env.example psych-chatbot-frontend/.env
cp .env.example .env            # Docker Compose build args only
```

Fill in the values in [Configuration](#configuration). Then apply the database
schema using the Supabase CLI:

```bash
supabase db push
supabase db seed
```

Or paste `supabase/migrations/0001_init.sql`, `0002_credibility.sql`,
`0003_role_guard.sql`, `0004_share_code_hash.sql`,
`0005_profile_update_grant.sql`, `0006_jobs_outbox.sql`,
`0007_job_cleanup.sql` and `seed.sql` into the Supabase SQL editor, in that
order. `0003` and `0004` are security-critical; `0004` revokes any pre-existing
share codes.

### 2. Download the emotion model

The ~300 MB model is intentionally **not** in Git:

```bash
cd backend
python -m venv venv
venv\Scripts\pip install -r requirements-dev.txt   # Windows
# or: source venv/bin/activate && pip install -r requirements-dev.txt
python scripts/download_model.py
```

Set `EMOTION_MODEL_REVISION` to pin a specific model revision for reproducibility.

### 3. Run locally

```bash
# Terminal 1
cd backend && uvicorn main:app --reload

# Terminal 2
cd psych-chatbot-frontend && npm ci && npm run dev
```

Open `http://localhost:5173`. The API is at `http://localhost:8000` (`/docs` for
Swagger UI).

### 4. Or run with Docker

```bash
docker compose --env-file .env up --build
```

The backend serves on `8000`, the frontend on `8080`. For hot reload use
`docker compose -f docker-compose.dev.yml up --build`.

---

## Configuration

### Backend (`backend/.env`)

| Variable | Required | Purpose |
| --- | --- | --- |
| `SUPABASE_URL` | ✅ | Project URL |
| `SUPABASE_ANON_KEY` | ✅ | Used with the caller's JWT so RLS applies |
| `SUPABASE_SERVICE_ROLE_KEY` | ✅ | JWT validation, admin/clinician consoles, account deletion |
| `GEMINI_API_KEY` | ✅ | Primary response generation |
| `GEMINI_CHAT_MODEL` | | Defaults to `gemini-2.5-flash` |
| `GEMINI_SUMMARY_MODEL` | | Defaults to `gemini-2.5-flash` |
| `OPENAI_API_KEY` | | Fallback provider; leave blank to run Gemini-only |
| `OPENAI_MODEL` | | Defaults to `gpt-4o-mini` |
| `OPENAI_BASE_URL` | | For OpenAI-compatible gateways |
| `LLM_PRIMARY_PROVIDER` / `LLM_FALLBACK_PROVIDER` | | Default `gemini` / `openai` |
| `LLM_TIMEOUT_SECONDS` | | Default `25` |
| `MEMORY_TOKEN_BUDGET` | | Default `1600` |
| `MEMORY_RECENT_TURNS` | | Default `8` |
| `MEMORY_SUMMARY_TRIGGER_TURNS` | | Default `12` |
| `DEFAULT_LOCALE` | | Default `en-NG` |
| `STREAMING_ENABLED` | | Default `true` |
| `ADMIN_EMAILS` / `CLINICIAN_EMAILS` | | Bootstrap roles before `profiles.role` is set |
| `ENVIRONMENT` | | `development` / `staging` / `production` |
| `APP_ORIGIN` | | Public frontend origin |
| `CORS_ORIGINS` | | Comma-separated explicit allowlist |
| `RATE_LIMIT_PER_MINUTE` | | Default `20`, per authenticated user |
| `MAX_MESSAGE_CHARS` | | Default `2000` |
| `MAX_JOURNAL_CHARS` | | Default `5000` |
| `INPUT_PRICE_PER_1K_USD` / `OUTPUT_PRICE_PER_1K_USD` | | Cost-per-active-user reporting |
| `GEMINI_DAILY_SPEND_USD` | | Estimated daily cap; `0` disables it. LLM replies fall back when reached; crisis detection stays local |
| `SPEND_ALERT_RATIO` | | Warn at this fraction of the cap (default `0.8`) |
| `RATE_LIMIT_BACKEND` | | `memory` (per process) or `redis` (shared across instances) |
| `REDIS_URL` | | Required when the Redis backend is selected |
| `HOST` / `PORT` | | Default `0.0.0.0:8000` |

`SUPABASE_KEY` is accepted as a legacy alias for the service-role key.

### Frontend (`psych-chatbot-frontend/.env`)

| Variable | Purpose |
| --- | --- |
| `VITE_SUPABASE_URL` | Public project URL |
| `VITE_SUPABASE_ANON_KEY` | Public anon key (safe for the browser) |
| `VITE_BACKEND_URL` | API base URL |

Vite inlines `VITE_*` values at **build time**. In Docker they are passed as
build args in `docker-compose.yml` / `docker-compose.prod.yml`.

---

## Database & Row-Level Security

`0001_init.sql`: `profiles`, `chat_history`, `gratitude_journal`, `consents`,
`safety_events`, `feedback`, `audit_logs`, `crisis_resources`.

`0002_credibility.sql`: `user_preferences`, `memory_summaries`, `assessments`,
`care_plans`, `module_progress`, `clinician_links`, `referrals`, `reports`,
`analytics_events`, `nps_responses`, plus `profiles.role` and chat metadata
(`locale`, `latency_ms`, `tokens_in`, `tokens_out`).

`0003_role_guard.sql` prevents users from writing their own `profiles.role`.
`0004_share_code_hash.sql` replaces `clinician_links.code` with `code_hash`
(SHA-256) and revokes existing shares on apply.
`0005_profile_update_grant.sql` restores ordinary profile edits blocked by
`0003`'s column-only grant.

- All user tables have RLS enabled with `user_id = auth.uid()` policies.
- `audit_logs`, `reports` and analytics reads have **no** user policy — only the
  service role can read them.
- `crisis_resources` is public read-only content.
- User rows cascade-delete with the auth user, so `/api/v1/account` deletion is complete.

After applying the migrations, run the checks in
[`docs/rls-checks.sql`](docs/rls-checks.sql) with two test users to confirm
cross-user reads/writes are impossible. See [`supabase/README.md`](supabase/README.md).

---

## API

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/health`, `/ready` | none | Liveness and readiness |
| GET | `/api/v1/me` | JWT | Role, locale, preferences |
| POST | `/chat` (`/api/v1/chat`) | JWT | Safety check + memory + hybrid reply |
| POST | `/api/v1/chat/stream` | JWT | SSE reply stream |
| GET | `/chat/history` | JWT | Own history, newest last |
| GET/PUT | `/api/v1/preferences` | JWT | Durable memory preferences |
| POST | `/journal` | JWT | Upsert today's gratitude entry |
| GET | `/journal/summary` | JWT | AI weekly reflection |
| GET | `/api/v1/clinical/modules` | none | CBT module catalogue |
| GET | `/api/v1/clinical/assessments` | none | Instruments + licensing |
| POST | `/api/v1/clinical/assessments` | JWT | Score PHQ-9 / GAD-7 (with safety protocol) |
| GET | `/api/v1/clinical/assessments/history` | JWT | Own screenings |
| GET/POST | `/api/v1/clinical/plan` | JWT | Read / regenerate care plan |
| GET | `/api/v1/clinical/progress` | JWT | Mood + screening trends |
| POST | `/api/v1/clinical/modules/{id}/progress` | JWT | Mark module progress |
| GET/POST | `/api/v1/clinician/shares` | JWT | List / create consent-based shares |
| DELETE | `/api/v1/clinician/share/{id}` | JWT | Revoke a share |
| GET | `/api/v1/clinician/report/{code}` | clinician/admin | Scoped, audited report |
| GET/POST | `/api/v1/clinician/referrals` | JWT | Referral requests |
| GET | `/api/v1/admin/safety-events` | admin | Crisis review queue |
| POST | `/api/v1/admin/safety-events/{id}/review` | admin | Mark reviewed |
| GET/POST/PATCH | `/api/v1/admin/crisis-resources` | admin | Manage resources |
| GET | `/api/v1/admin/model-quality` | admin | Emotion/provider mix, confidence, latency |
| GET | `/api/v1/admin/analytics` | admin | Product metrics |
| GET | `/api/v1/admin/observability` | admin | Process-local request metrics, estimated LLM spend, rate-limit backend |
| POST | `/api/v1/consent` | JWT | Record consent version |
| POST | `/api/v1/feedback` | JWT | Thumbs up/down |
| POST | `/api/v1/nps` | JWT | NPS response |
| POST | `/api/v1/analytics/events` | JWT | Product event |
| GET | `/api/v1/account/export` | JWT | Export own data (audited) |
| DELETE | `/api/v1/account` | JWT | Delete account (audited) |

Rate limits apply per user; a 429 response includes `Retry-After`.

---

## Testing

```bash
# Backend
cd backend
venv\Scripts\python.exe -m pytest
venv\Scripts\python.exe -m ruff check .

# Frontend
cd psych-chatbot-frontend
npm run lint
npm run build
```

CI runs all of the above plus gitleaks secret scanning on every push and PR, and
a (currently reporting-only) dependency scan. See
[`docs/SECURITY-DEBT.md`](docs/SECURITY-DEBT.md).

---

## Deployment

See [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) for the full runbook.

- Multi-stage frontend build; `VITE_*` supplied as build args. The final image
  is `nginx-unprivileged`.
- Backend downloads the model at build time and runs as non-root `appuser` with
  a health check.
- `docker-compose.prod.yml` publishes only ports 80/443 on the TLS edge proxy;
  every service has a healthcheck and `restart: always`.
- The edge proxy enforces HSTS and disables buffering for the SSE endpoint.
- Staging and production use separate env files, Supabase projects and keys.
- Structured JSON request logs go to stdout (`request_id`, route template,
  status, duration) with no message bodies. 500 responses include the
  `request_id` for correlation.
- `/api/v1/admin/observability` exposes process-local counters and estimated
  LLM spend. Counters are per process; aggregate in the log pipeline. Set
  `RATE_LIMIT_BACKEND=redis` with `REDIS_URL` for shared rate limits across
  instances, and `GEMINI_DAILY_SPEND_USD` for a spend cap.
- A `worker` container runs the durable job queue alongside the API; see
  [`docs/BACKGROUND_JOBS.md`](docs/BACKGROUND_JOBS.md). Apply migration `0006`
  before enabling it.
- Infrastructure is Terraform (`deploy/terraform`); backups and the restore
  drill are in [`docs/BACKUP_DR.md`](docs/BACKUP_DR.md).

```bash
docker compose --env-file deploy/env/production.env \
  -f docker-compose.prod.yml up -d --build
```

---

## Security

See [`SECURITY.md`](SECURITY.md) for vulnerability reporting and credential
rotation, [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md) for the threat model,
and [`docs/INCIDENT_RESPONSE.md`](docs/INCIDENT_RESPONSE.md) for the incident
plan. Key rotation is a manual, provider-side action — removing a key from
`HEAD` is not sufficient.

The data-flow inventory and DPIA draft are in
[`docs/DPIA_DRAFT.md`](docs/DPIA_DRAFT.md); it needs legal/DPO completion before
pilot. Translation and crisis-language review materials are in
[`docs/TRANSLATION_REVIEW_PACK.md`](docs/TRANSLATION_REVIEW_PACK.md).

Sensitive-data access (`account.export`, `account.delete`, clinician report
reads, every admin read/write) is written to `audit_logs`, which has no
user-facing RLS policy.

---

## Clinical safety & licensing

- **PHQ-9 / GAD-7** are reproduced verbatim with published thresholds. Both are
  free to use with attribution; legal review is still required before commercial
  launch. Licensing metadata is exposed by `GET /api/v1/clinical/assessments`.
- **Self-harm protocol.** Any positive PHQ-9 item 9 flags the result, creates a
  `safety_events` row and returns crisis contacts. The score is never presented
  alone.
- **Human review.** The draft triage and escalation workflow is in
  [`docs/CLINICAL_SAFETY_SOP.md`](docs/CLINICAL_SAFETY_SOP.md). It requires
  clinical sign-off and named on-call contacts before a public pilot.
- **Detector evaluation.** [`docs/CRISIS_EVALUATION.md`](docs/CRISIS_EVALUATION.md)
  documents the labelled golden set, CI regression check and clinical review
  protocol. The shipped set is an unreviewed seed, not clinical evidence.
- **CBT modules** carry an evidence base and explicit contraindications.
- **Translations.** Pidgin/Yoruba/Hausa/Igbo clinical and crisis wording is a
  first pass and must be reviewed by native-speaking clinicians. Screening
  instruments are **not** translated. See
  [`docs/I18N_REVIEW.md`](docs/I18N_REVIEW.md) and the required validation path
  in [`docs/INSTRUMENT_TRANSLATION_PROTOCOL.md`](docs/INSTRUMENT_TRANSLATION_PROTOCOL.md).

---

## Roadmap

Delivered in this pass: conversation memory, streaming, provider abstraction,
five-locale localization, CBT + screening + care plans, clinician sharing and
referrals, analytics, admin/safety console, TLS edge deployment, IaC, backups,
threat model and audit logging.

Still needed before a public pilot:

- Native-speaker and clinical review of all translations and safety keywords
- Validated Yoruba/Hausa/Igbo translations of PHQ-9/GAD-7
- Real-world evaluation of the crisis classifier (sensitivity/specificity)
- Distributed rate limiting and a durable retry queue for multi-instance deploys
- Closing the dependency advisories in [`docs/SECURITY-DEBT.md`](docs/SECURITY-DEBT.md)
- Pilot study and outcome evidence; DPIA and provider DPAs. See the draft
  [`docs/PILOT_EVALUATION.md`](docs/PILOT_EVALUATION.md) for design, outcomes,
  safety gates and reporting rules.
