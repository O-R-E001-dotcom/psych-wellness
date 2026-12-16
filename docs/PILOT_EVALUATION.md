# Pilot and evaluation plan

> **Status: DRAFT.** This is a feasibility and safety-monitoring plan, not a
> clinical trial protocol. It does not establish efficacy. An ethics/IRB review
> and a licensed clinician's sign-off are required before recruitment.

## 1. What this pilot can and cannot show

SoulSync is a self-help wellness tool. The pilot can answer:

- Can adults opt in, consent, and use the chat, journal and check-ins without
  excessive friction?
- Are safety flags reviewed by a human within the SOP targets?
- Do engagement and retention look plausible for a larger study?
- Do participants find the experience acceptable (NPS, feedback)?

It **cannot** show that SoulSync treats depression or anxiety, reduces clinical
symptoms, or prevents self-harm. There is no control group, participants
self-select, and PHQ-9/GAD-7 are screening instruments rather than diagnostic
outcomes. Public claims must stay within the feasibility framing in §10.

## 2. Go / no-go checklist

Every item must be ticked before recruitment opens:

- [ ] Licensed clinician has signed `CLINICAL_SAFETY_SOP.md`, including §9 named contacts.
- [ ] On-call rotation covers all hours the service is available; SOP response targets are achievable.
- [ ] Native-speaker clinical review of crisis wording and safety keywords is complete (`I18N_REVIEW.md`).
- [ ] PHQ-9/GAD-7 licensing and verbatim wording reviewed (SOP §8).
- [ ] Crisis-detection evaluation set expanded and passing; false-negative review completed.
- [ ] `GEMINI_DAILY_SPEND_USD` set; `REDIS_URL` configured if more than one backend instance runs.
- [ ] Backup and restore drill recorded (`BACKUP_DR.md`).
- [ ] `INCIDENT_RESPONSE.md` roles names filled; one SEV1 drill completed.
- [ ] Ethics/IRB approval or documented exemption obtained; NDPA 2023 notice and consent wording reviewed.
- [ ] Production guardrails clean at startup (`production_guardrails()` returns no problems).

## 3. Design

| Item | Plan |
| --- | --- |
| Type | Single-arm, observational feasibility pilot |
| Duration | 8 weeks per participant, plus a 4-week follow-up measurement |
| Target sample | 30–50 adults (18+), resident in Nigeria, voluntary opt-in |
| Recruitment | Community partners and social media; no payment for clinical outcomes |
| Inclusion | 18+, owns a phone, able to give consent in English or a supported locale |
| Exclusion | Under 18; active suicidal intent or acute crisis at enrolment (route to human services immediately); inability to give informed consent |
| Withdrawal | Any time, in-app: `DELETE /api/v1/account`; no penalty |

People excluded for acute crisis are not "screened out and left alone" — they
receive the emergency contacts and a referral path per the SOP.

## 4. Outcomes and definitions

All figures come from existing authenticated endpoints; no ad-hoc data export
is required.

| Outcome | Definition | Source |
| --- | --- | --- |
| Enrolment/activation | Users who accepted consent **and** completed a chat and a journal entry within 7 days | `/api/v1/consent`, `/api/v1/admin/analytics` → `activation` |
| Weekly active users | Distinct users with any chat/journal activity in the last 7 days | `admin/analytics` → `users.weeklyActive` |
| D7 / D30 retention | Share of a signup cohort active on or after day 7 / 30 | `admin/analytics` → `retention` |
| Sessions/week | Mean distinct active days per weekly-active user | `admin/analytics` → `sessionsPerWeek` |
| Mood trajectory | Mean journal `mood_score`, first 2 weeks vs last 2 weeks | `admin/analytics` → `moodImprovement` |
| Screening change | PHQ-9/GAD-7 first vs latest score and severity band; report as change, not response rate | `/api/v1/clinical/assessments/history` |
| Safety process | `high`/`imminent` events reviewed within SOP target; time from creation to `reviewed_at` | `/api/v1/admin/safety-events`, `admin/analytics` → `crisis.reviewRate` |
| Acceptability | NPS and thumbs up/down share | `admin/analytics` → `nps`, `admin/model-quality` → `feedback` |
| Model quality | Emotion distribution, mean confidence, p95 latency, negative feedback share | `/api/v1/admin/model-quality` |
| Cost | Estimated spend per monthly active user | `admin/analytics` → `cost`, `admin/observability` → `spend` |
| Clinician uptake | Shares created, reports opened, referrals requested, revoked codes | `clinician_links`, `reports`, `referrals` (service-role audit) |

## 5. Data handling

- Consent version `2026-02` is already recorded server-side before chat unlocks.
  The pilot notice must state the evaluation purpose explicitly and be a
  separate, optional opt-in — do not bundle research consent into the general
  product consent.
- Researchers see aggregates from the admin endpoints. Any row-level review of
  `safety_events` or `reports` is service-role only and written to `audit_logs`.
- For analysis, export only identifiers needed for cohorting. Pseudonymise by
  hashing `user_id` before placing data in a spreadsheet; keep the mapping in a
  separate access-controlled file.
- Do not export raw chat or journal text for research unless participants gave
  separate explicit consent. The `message_excerpt` field is capped at 500
  characters and is only for safety review.
- Participants can delete all their data at any time via the in-app control;
  deletion cascades through RLS-linked tables.

## 6. Measurement schedule

| Time | What |
| --- | --- |
| Enrolment | Consent, demographics (age band, locale), baseline PHQ-9/GAD-7 if participant chooses |
| Weekly | Chat/journal activity, module progress, safety events, feedback |
| Week 4 | Repeat screening optional, NPS prompt |
| Week 8 | Endline screening optional, NPS, structured acceptability questions |
| Week 12 | Follow-up measurement where contact consent was given |

Screening is optional at each point. Never present a bare score to a participant
with a positive self-harm item — return crisis resources and the human-review
path per SOP §6.

## 7. Safety monitoring and stopping rules

- **Continuous:** all `high`/`imminent` `safety_events` reviewed per SOP; any
  unreviewed event past its target is a SEV2 process failure.
- **Weekly:** sample 10 closed events for review quality; check false-positive
  reasons and add missed phrasings to `core/safety.py` with tests.
- **Monthly:** review the outcome table below and `admin/analytics` crisis review
  rate; log decisions in the pilot log.
- **Stop the pilot immediately if:** any participant dies by suicide or is
  hospitalised in connection with app use; any `high`/`imminent` event goes
  unreviewed beyond target; a cluster of missed crisis phrasings is found; a
  cross-user data exposure occurs; or clinical review capacity is lost.
- Escalate stops through `INCIDENT_RESPONSE.md` with the safety lead as IC.

## 8. Analysis plan

Descriptive only: counts, percentages, means with ranges, and paired change for
participants with both baseline and endline scores. Report confidence intervals
where practical but label estimates as exploratory. Record missingness by
outcome. Do not compare against a control group, do not adjust for confounders
beyond describing them, and do not report "response" or "remission" rates.

## 9. Results template

| Outcome | Baseline (n) | Week 4 (n) | Week 8 (n) | Change / note |
| --- | --- | --- | --- | --- |
| Activation rate | | | | |
| Weekly active users | | | | |
| D7 / D30 retention | | | | |
| Sessions/week | | | | |
| Mean mood score | | | | |
| PHQ-9 mean score | | | | |
| GAD-7 mean score | | | | |
| High events reviewed on time | | | | |
| NPS | | | | |
| Negative feedback share | | | | |
| Estimated cost / MAU | | | | |

Attach a short narrative on what participants found confusing, which safety
patterns were missed, and which product changes are proposed.

## 10. Reporting rules

Allowed: “an 8-week feasibility pilot with 30–50 adults showed engagement and
acceptability signals; safety flags were reviewed under a documented SOP.”

Not allowed: “clinically proven”, “treats depression/anxiety”, “prevents
suicide”, or any efficacy claim from this design.

## 11. Sign-off

| Role | Name | Date | Signature |
| --- | --- | --- | --- |
| Clinical lead | _pending_ | | |
| Ethics/IRB representative | _pending_ | | |
| Safety lead | _pending_ | | |
| Product owner | _pending_ | | |
