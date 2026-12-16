# Data Protection Impact Assessment — DRAFT

> **Draft for legal/DPO review. Not an approved DPIA.** Fields marked
> _pending_ must be completed before a public pilot. This document describes
> what the code actually does; it does not make a legal determination under the
> Nigeria Data Protection Act 2023 (NDPA).

## 1. Processing overview

| Item | Description |
| --- | --- |
| Controller | _pending (legal entity name)_ |
| Purpose | Provide self-help wellness support, journaling, screening signposts, clinician sharing and safety review |
| Nature of processing | Account management, AI-generated replies, mood/screening scores, crisis flags, audit logs, product analytics |
| Scale | Pilot target 30–50 adults; production scale _pending_ |
| Data subjects | Adult app users (18+), clinician reviewers, safety reviewers |
| Vulnerable groups | Users disclosing distress or suicidal ideation; extra safeguards in `CLINICAL_SAFETY_SOP.md` |
| DPO contact | _pending_ |

## 2. Data inventory

| Category | Fields / tables | Purpose | Access |
| --- | --- | --- | --- |
| Account | `auth.users`, `profiles` (locale, age_band, role) | Authentication, personalisation, role checks | User (own row, RLS); service role for bootstrap |
| Chat | `chat_history` (message, reply, emotion, confidence, model, locale, latency, tokens) | Conversation continuity, model-quality metrics | User (RLS); service role for admin only |
| Journal | `gratitude_journal` (entry, mood_score, entry_date) | Mood tracking, PDF export | User (RLS) |
| Clinical | `assessments`, `care_plans`, `module_progress` | Screening scores, care plan, progress | User (RLS) |
| Consent | `consents` (version, method, timestamp) | Audit of consent | User insert/select; service role for audit |
| Safety | `safety_events` (severity, detected_by, action_taken, excerpt ≤500 chars) | Human review of crisis flags | Service role only |
| Clinician | `clinician_links` (hashed code, scopes, expiry), `referrals`, `reports` | Consent-based sharing and audit | Owner via RLS; service role for report reads |
| Analytics | `analytics_events`, `nps_responses`, `audit_logs` | Product metrics, governance | Service role only for reads |
| Jobs | `jobs_outbox` (payload may include message text/excerpts) | Durable background writes | Service role only; deleted after 7 days |
| Logs | Structured JSON stdout (request id, route, status, duration) | Reliability and correlation | Operations; no message bodies |

## 3. Recipients and subprocessors

| Recipient | Role | Location | DPA status |
| --- | --- | --- | --- |
| Supabase | PostgreSQL, Auth, storage of all app data | _pending_ | _pending_ |
| Google Gemini | Primary response generation and weekly summaries | _pending_ | _pending_ |
| OpenAI | Fallback provider, **only if `OPENAI_API_KEY` is configured** | _pending_ | _pending_ |
| Hosting / CDN | Application and Nginx edge | _pending_ | _pending_ |
| Safety reviewers | Named internal staff (`CLINICAL_SAFETY_SOP.md` §9) | Nigeria / _pending_ | Internal policy |

No data is sold. Raw chat text is never sent to analytics tools; only model
providers receive the prompt needed to generate a reply.

## 4. Security controls actually implemented

- Row-Level Security on all 18 user tables; every user request uses an anon-key
  client plus the caller's JWT.
- Service-role key is server-only; used for JWT validation, account deletion,
  admin/clinician reads and audited writes.
- `profiles_role_guard` prevents users from self-assigning admin/clinician roles.
- Share codes stored as SHA-256 digests, expiring and revocable, bound to the
  clinician's email.
- CORS allowlist, strict CSP at the edge, HTTPS/HSTS, non-root containers.
- Rate limiting (in-memory or Redis), estimated daily LLM spend cap.
- Append-only `audit_logs` for sensitive reads/writes; 500 responses include a
  request id for correlation.
- Account export and deletion controls implemented in the UI; deletion cascades
  through foreign keys.

## 5. Risks and mitigations

| Risk | Impact | Mitigation | Residual |
| --- | --- | --- | --- |
| Cross-user data access | High | RLS + user-scoped client + CI contract tests | _pending_ |
| Service-role key exposure | Critical | Server-only env, no image layers, rotation runbook | _pending_ |
| LLM provider sees sensitive prompts | High | Provider DPAs, configured no-training settings, minimal prompts | _pending_ |
| Crisis phrase missed | Critical | Layered detection, clinical review, golden-set evaluation, SOP | _pending_ |
| False-positive crisis flag | Medium | Negation handling, human review, false-positive tracking | _pending_ |
| Sensitive data in job payloads | Medium | Service-role-only table, 7-day cleanup | _pending_ |
| Over-retention | Medium | User deletion cascade, job cleanup; retentions _pending_ | _pending_ |
| Multi-instance rate-limit bypass | Medium | Redis backend available; must be deployed | _pending_ |
| Transfer outside Nigeria | High | Region/provider review _pending_ | _pending_ |

## 6. Data subject rights

- Access/export: in-app **Download my data** → `GET /api/v1/account/export`.
- Deletion: in-app **Delete my account** → `DELETE /api/v1/account`, cascading
  rows. Safety events may be retained under a documented legal hold (_pending_).
- Correction: profile fields editable in-app; other clinical corrections handled
  by _pending_ process.
- Withdrawal of consent: contact _pending_; note that recorded consent versions
  are audit evidence and are not erased by clearing browser storage.
- Complaints: DPO contact _pending_; NDPA complaint route _pending_.

## 7. Retention schedule (to be set by legal)

| Data | Proposed retention | Approved? |
| --- | --- | --- |
| Chat / journal | While account active | _pending_ |
| Safety events | _pending_ | _pending_ |
| Consent records | _pending_ | _pending_ |
| Audit logs | _pending_ | _pending_ |
| Finished jobs | 7 days (implemented) | _pending_ |
| Backups | _pending_ (see `BACKUP_DR.md`) | _pending_ |

## 8. Conclusion and sign-off

_The DPIA is incomplete. Do not treat this draft as approval to process real
user data at pilot scale._

| Role | Name | Date | Signature |
| --- | --- | --- | --- |
| Controller representative | _pending_ | | |
| DPO | _pending_ | | |
| Clinical lead | _pending_ | | |
| Security lead | _pending_ | | |
