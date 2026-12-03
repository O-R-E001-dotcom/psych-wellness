# Threat model

Scope: the SoulSync web app, its API, the Supabase project and the model
providers. Reviewed at each release; owners are named in `SECURITY.md`.

## Assets

| Asset | Sensitivity | Where |
| --- | --- | --- |
| Chat transcripts (may contain crisis content) | Critical | Supabase `chat_history`, model provider logs |
| Journal entries and mood scores | High | `gratitude_journal` |
| Screening results (PHQ-9/GAD-7) | High | `assessments` |
| Safety events and reviewer notes | Critical | `safety_events` |
| Clinician share codes and reports | High | `clinician_links`, `reports` |
| Audit trail | High (integrity) | `audit_logs` |
| Provider API keys | Critical | secret manager |
| Supabase service-role key | Critical | backend only |

## Actors

- **Anonymous internet** – scanners, credential stuffers.
- **Authenticated user** – legitimate, but may try to read other users' data.
- **Malicious user** – prompt injection, abuse of the model, scraping.
- **Insider (clinician/admin)** – has legitimate broad read access.
- **Compromised dependency** – supply-chain.
- **Model provider** – processes prompt text off-system.

## Threats and mitigations

| # | Threat | Impact | Mitigation |
| --- | --- | --- | --- |
| T1 | Cross-user data read via IDOR | Critical | User-scoped Supabase client + RLS on every table; service role never used for user reads; `tests/test_rls_contract.py` |
| T2 | Service-role key leak | Critical | Server-only env, never in build layers or client bundle; rotation runbook in `SECURITY.md` |
| T3 | Prompt injection ("ignore previous instructions") | High | Delimited, XML-escaped user turns; injection heuristics; audit event `chat.injection_suspected`; model told content is data |
| T4 | Crisis message missed | Critical | Conservative keyword set in 5 languages + emotion model + PHQ-9 item 9 + human review queue; every flag audited |
| T5 | Model hallucinates diagnosis/treatment | High | System prompt forbids diagnosis/prescribing; UI disclaimer on every clinical surface; screening answers validated server-side |
| T6 | Clinician share code guessed or leaked | High | 96-bit `token_urlsafe` code stored only as SHA-256, expiry (fail-closed on malformed values), revocation, role check, clinician-to-share email binding, audit on every report read, raw messages cannot be shared |
| T7 | Insider over-reach | High | Every admin/clinician read writes `audit_logs`; least-privilege role column; production admin access limited to on-call |
| T8 | Stolen user JWT | High | Short-lived Supabase JWTs, HTTPS only, no token in URLs; CSP blocks script injection |
| T9 | XSS in rendered model output | High | `react-markdown` without raw HTML; strict CSP without `unsafe-eval`; user text escaped before prompting |
| T10 | Credential stuffing | Medium | Supabase rate limits, generic auth errors, `limit_req` at the edge, per-user API rate limit |
| T11 | Runaway model spend | Medium | Per-user rate limit, `max_output_tokens`, memory token budget, spend alerts, provider fallback |
| T12 | Vulnerable dependency | High | Dependabot, `pip-audit`, `npm audit` in CI, pinned lockfile, images rebuilt weekly |
| T13 | Backup theft | High | Backups encrypted with GPG, offsite bucket with SSE, retention limits |
| T14 | Log leakage of message text | High | Backend logs identifiers and counts, not content; `save_chat_to_db` logs failures without payload |
| T15 | SSE stream hijack / injection | Medium | `Cache-Control: no-store`, `X-Accel-Buffering: no`, JSON-encoded SSE data, same-origin auth header |
| T16 | Data residency / third-party processing | High | Documented in the privacy policy; provider selection is configurable; user data export and deletion endpoints |

## Explicit non-goals

- SoulSync is **not** an emergency service. It never promises response times.
- It does not diagnose or prescribe. Screening scores are shown with a
  disclaimer and are never presented as a diagnosis.
- It does not process payment data.

## Residual risks

1. **Provider-side retention.** Prompts reach Gemini/OpenAI under their terms.
   Review DPAs before launch and consider a zero-retention tier.
2. **Keyword false negatives.** Paraphrased ideation can be missed. The emotion
   model and PHQ-9 item 9 reduce but do not remove this risk; human review of
   flagged sessions is mandatory.
3. **Translation quality.** Pidgin/Yoruba/Hausa/Igbo clinical wording is
   first-pass and must be reviewed by native-speaking clinicians
   (`docs/I18N_REVIEW.md`).

## Review log

| Date | Change | Reviewer |
| --- | --- | --- |
| 2026-12-03 | Initial model; added memory, streaming, clinical, clinician and admin surfaces | Engineering |
