# SoulSync AI 🇳🇬

A culturally aware, safety-first wellness companion for Nigeria. SoulSync combines a local emotion classifier with Gemini to offer gentle, CBT-informed support in English and Nigerian Pidgin — plus a gratitude journal with mood tracking.

> **Not a medical service.** SoulSync does not diagnose, prescribe, or provide crisis intervention. If you are in immediate danger, call **112** or one of the crisis lines in the app.

---

## Contents

- [Architecture](#architecture)
- [Repository layout](#repository-layout)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Database & Row-Level Security](#database--row-level-security)
- [API](#api)
- [Testing](#testing)
- [Deployment](#deployment)
- [Security](#security)
- [Roadmap](#roadmap)

---

## Architecture

```mermaid
flowchart LR
    U[Browser / PWA] -- "Supabase JWT" --> API[FastAPI backend]
    U -- "anon key + JWT (client SDK)" --> SB[(Supabase Auth & Postgres)]
    API -- "anon key + caller JWT (RLS enforced)" --> SB
    API -- "service role (JWT verify, account delete only)" --> SB
    API -- "emotion classification" --> M[Local DistilRoBERTa model]
    API -- "generate reply / weekly summary" --> G[Google Gemini]
    API -- "audit only" --> SA[(safety_events table)]
```

**Security boundary:** ordinary reads/writes always use the *user-scoped* Supabase client (anon key + the caller's JWT), so Postgres RLS is enforced. The service-role key never leaves the backend and is reserved for token validation and account deletion.

**Response pipeline:** crisis keyword check → local emotion model → Gemini with a bounded 10-turn history, one-question-at-a-time system instruction, 25 s timeout, and a safe fallback reply. Chat turns are persisted in a background task.

---

## Repository layout

```
.
├── backend/                     # FastAPI service
│   ├── core/
│   │   ├── agents.py            # Hybrid emotion + Gemini pipeline
│   │   ├── config.py            # All environment/config access
│   │   ├── database.py          # User-scoped vs service-role Supabase clients
│   │   ├── rate_limit.py        # In-process per-user limiter
│   │   └── safety.py            # Crisis keywords + Nigerian resources
│   ├── scripts/download_model.py
│   ├── tests/                   # 33 backend tests
│   ├── Dockerfile
│   └── requirements*.txt
├── psych-chatbot-frontend/      # React 19 + Vite PWA
│   ├── src/features/            # chat, journal, auth
│   ├── src/legal/               # privacy policy + terms
│   ├── public/                  # manifest, service worker, icon
│   └── Dockerfile + nginx.conf
├── supabase/
│   ├── migrations/0001_init.sql # Schema, indexes, RLS policies, grants
│   ├── seed.sql                 # Crisis resources
│   └── README.md
├── docs/rls-checks.sql          # Manual RLS verification script
├── .github/workflows/ci.yml     # Lint, tests, build, secret scan
├── docker-compose.yml           # Production
└── docker-compose.dev.yml       # Local hot reload
```

This is a **single monorepo**. The former nested Git histories are archived outside the working tree; do not re-add them.

---

## Quick start

### Prerequisites

- Python 3.11+ and Node 22+
- A Supabase project
- A Google AI Studio API key
- Docker Desktop (only for the container path)

### 1. Configure

```bash
cp backend/.env.example backend/.env
cp psych-chatbot-frontend/.env.example psych-chatbot-frontend/.env
cp .env.example .env            # Docker Compose build args only
```

Fill in the values in [Configuration](#configuration). Then apply the database schema using the Supabase CLI:

```bash
supabase db push
supabase db seed
```

Or paste `supabase/migrations/0001_init.sql` and `supabase/seed.sql` into the Supabase SQL editor.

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

Open `http://localhost:5173`. The API is at `http://localhost:8000` (`/docs` for Swagger UI).

### 4. Or run with Docker

```bash
docker compose --env-file .env up --build
```

The backend serves on `8000`, the frontend on `8080`. For hot reload use `docker compose -f docker-compose.dev.yml up --build`.

---

## Configuration

### Backend (`backend/.env`)

| Variable | Required | Purpose |
| --- | --- | --- |
| `SUPABASE_URL` | ✅ | Project URL |
| `SUPABASE_ANON_KEY` | ✅ | Used with the caller's JWT so RLS applies |
| `SUPABASE_SERVICE_ROLE_KEY` | ✅ | JWT validation + account deletion only |
| `GEMINI_API_KEY` | ✅ | Response generation and weekly summaries |
| `GEMINI_CHAT_MODEL` | | Defaults to `gemini-2.5-flash` |
| `GEMINI_SUMMARY_MODEL` | | Defaults to `gemini-2.5-flash` |
| `EMOTION_MODEL_DIR` | | Defaults to `backend/models/emotion` |
| `EMOTION_MODEL_ID` | | Hugging Face repo ID for `download_model.py` |
| `CORS_ORIGINS` | | Comma-separated explicit allowlist |
| `RATE_LIMIT_PER_MINUTE` | | Default `20`, per authenticated user |
| `MAX_MESSAGE_CHARS` | | Default `2000` |
| `MAX_JOURNAL_CHARS` | | Default `5000` |
| `HOST` / `PORT` | | Default `0.0.0.0:8000` |

`SUPABASE_KEY` is accepted as a legacy alias for the service-role key.

### Frontend (`psych-chatbot-frontend/.env`)

| Variable | Purpose |
| --- | --- |
| `VITE_SUPABASE_URL` | Public project URL |
| `VITE_SUPABASE_ANON_KEY` | Public anon key (safe for the browser) |
| `VITE_BACKEND_URL` | API base URL |

Vite inlines `VITE_*` values at **build time**. In Docker they are passed as build args in `docker-compose.yml`.

---

## Database & Row-Level Security

Tables: `profiles`, `chat_history`, `gratitude_journal`, `consents`, `safety_events`, `feedback`, `audit_logs`, `crisis_resources`.

- All user tables have RLS enabled with `user_id = auth.uid()` policies.
- `audit_logs` has **no** user policy — only the service role can read it.
- `crisis_resources` is public read-only content.
- User rows cascade-delete with the auth user, so `/api/v1/account` deletion is complete.

After applying the migration, run the checks in [`docs/rls-checks.sql`](docs/rls-checks.sql) with two test users to confirm cross-user reads/writes are impossible. See [`supabase/README.md`](supabase/README.md) for details.

---

## API

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/health`, `/ready` | none | Liveness and readiness |
| POST | `/chat` (`/api/v1/chat`) | JWT | Safety check + hybrid reply |
| GET | `/chat/history` | JWT | Own history, newest last |
| POST | `/journal` | JWT | Upsert today's gratitude entry |
| GET | `/journal/summary` | JWT | AI weekly reflection |
| POST | `/api/v1/consent` | JWT | Record consent version |
| POST | `/api/v1/feedback` | JWT | Thumbs up/down |
| GET | `/api/v1/account/export` | JWT | Export own data |
| DELETE | `/api/v1/account` | JWT | Delete account and cascading rows |

Rate limits apply per user; a 429 response includes `Retry-After`.

---

## Testing

```bash
# Backend
cd backend
venv\Scripts\python.exe -m pytest        # 33 tests
venv\Scripts\python.exe -m ruff check .

# Frontend
cd psych-chatbot-frontend
npm run lint
npm run build
```

CI runs all of the above plus gitleaks secret scanning on every push and PR.

---

## Deployment

- Images build without secrets in layers; the backend downloads the model at build time and runs as a non-root user with a health check.
- The frontend uses `nginx-unprivileged`, SPA fallback routing, immutable asset caching, security headers, and a service worker that caches **only** the app shell — never API or Supabase responses.
- Set `CORS_ORIGINS` to your real domain and tighten the `Content-Security-Policy` in `nginx.conf` before going live.
- Use HTTPS everywhere and inject secrets from your platform's secret manager.

---

## Security

See [`SECURITY.md`](SECURITY.md) for vulnerability reporting, credential rotation, and history-purge instructions. Key rotation is a manual, provider-side action — removing a key from `HEAD` is not sufficient.

---

## Roadmap

Delivered in this P0 pass: monorepo flattening, secret guardrails, user-scoped data access, RLS, input validation, rate limiting, crisis detection coverage, backend tests, CI, and reproducible Docker builds.

Still needed before a public pilot:

- Clinical safety evaluation and documented human review of `safety_events`
- Privacy/consent UX wired to `/api/v1/consent` and data export/delete controls
- Observability, Gemini spend alerts, and distributed rate limiting for multi-instance deployments
- Frontend unit/component tests
- Pilot study and evidence of outcomes
