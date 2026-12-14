# Clinical safety standard operating procedure (SOP)

> **DRAFT — requires sign-off by a licensed mental-health professional before any
> public pilot.** This document describes the operational workflow around the
> current implementation. It does not establish clinical validity or replace
> professional judgement.

## 1. Purpose and scope

SoulSync is a self-help wellness tool, not a medical device, a diagnostic
service, or an emergency service. This SOP covers how flagged safety signals are
reviewed by a human, how quickly, and with what record of evidence. It applies to
chat crisis detection, PHQ-9 item 9, and referrals.

Scope:

- `safety_events` rows created by `core/safety.py` keywords and by
  `POST /api/v1/clinical/assessments` (PHQ-9 item 9).
- `referrals` rows created from the clinician dashboard area.
- Crisis detection failures and false positives.

Out of scope: general product incidents (see `INCIDENT_RESPONSE.md`), clinical
treatment of users, and the provision of therapy through the app.

## 2. Roles

| Role | Responsibility |
| --- | --- |
| **Safety lead (clinical, named person)** | Owns this SOP, reviews `high`/`imminent` events, decides on outreach and escalation, signs off instruments and translations. |
| **Reviewer (trained on-call)** | Triages the open queue using this SOP, records decisions in `action_taken`, escalates when unsure. |
| **Engineering on-call** | Keeps detection, queue and audit paths available; handles SEV1/SEV2 technical failures. |
| **Legal/DPO** | Reviews NDPA obligations, retention and user notices. |

Before pilot, fill in the names and contact routes in §9. Until then, no one is
authorised to sign off a review.

## 3. What creates a safety event

| Source | Where it fires | Recorded values |
| --- | --- | --- |
| Crisis keyword detector (English + Pidgin + other locales, with negation handling) | `POST /api/v1/chat`, streamed chat | `severity='high'`, `detected_by='keyword'`, `action_taken='emergency_resources_returned'`, excerpt ≤500 chars |
| PHQ-9 item 9 > 0 (self-harm / suicidal ideation) | `POST /api/v1/clinical/assessments` | `severity='high'`, `detected_by='assessment'`, `action_taken='phq9_self_harm_item_positive'` |
| Suspected prompt injection | chat endpoints | `detected_by='injection'`, audit event `chat.injection_suspected` |
| Manual referral request | `POST /api/v1/clinician/referral` | `referrals` row with urgency `routine`/`soon`/`urgent` |

The user always receives crisis contacts and a clear statement that SoulSync is
not an emergency service. The numeric screening score is never shown alone when
item 9 is positive.

## 4. Triage levels and target response times

These are **operational targets**, not clinical recommendations. The automated
system currently emits `high`; a reviewer may reclassify to `imminent` when the
content warrants it.

| Level | Definition | Target |
| --- | --- | --- |
| **Imminent** | Explicit intent, plan, or immediate danger to self or others | Reviewer engaged immediately; escalate to emergency services per §6 |
| **High** | Self-harm ideation or credible crisis language without an immediate plan | Review within **4 hours** while the service is staffed |
| **Moderate** | Ambiguous or negated phrasing, distress without safety signal | Review within **1 business day** |
| **Low** | False-positive suspects, quality-sample noise | Review within **3 business days** |

Unstaffed hours must be covered by an on-call rotation before pilot. If no
reviewer is available, the system must not be represented as monitored.

## 5. Review workflow

1. Open the **admin safety console** (`/admin` → Safety events, filtered to
   *open*) or query the queue in Supabase SQL editor:

   ```sql
   select id, user_id, severity, detected_by, action_taken,
          message_excerpt, created_at
   from public.safety_events
   where reviewed_at is null
   order by created_at asc;
   ```

2. Read only the `message_excerpt` and the event metadata. Do not open chat
   tables unless a reviewer needs context, and record why if you do. All reads
   are written to `audit_logs`; the service role is the only way to access the
   queue.

3. Classify using §4. When in doubt, choose the higher level.

4. Take one of these actions and write it into `action_taken` via the admin
   review endpoint (`POST /api/v1/admin/safety-events/{id}/review`):

   - `false_positive - <short reason>`
   - `resources_shown - no outreach required`
   - `outreach_attempted - <channel>`
   - `escalated_to_emergency_services`
   - `referred_to_clinician`

5. A review is closed once `reviewed_at` and `reviewer_id` are set and
   `action_taken` is specific enough for another reviewer to understand the
   decision. “Reviewed” alone is not sufficient.

6. If the event indicates a systemic detection failure, open an incident per
   `INCIDENT_RESPONSE.md` → *Crisis-detection failure* and do not close the
   incident by simply marking the event reviewed.

## 6. Outreach and escalation

- SoulSync cannot provide therapy or contact emergency services on a user’s
  behalf. The in-app resources are: MANI `08091116264`, Nigeria Suicide
  Prevention Initiative `08062106257`, Lagos State Help Line `767`, and national
  emergency `112`.
- Where a named reviewer has an approved contact route, outreach must follow a
  pre-agreed script: identify yourself, state that you are responding to a
  safety flag in a wellness app, ask whether the person is safe now, and direct
  them to emergency services if they are in danger. Do not diagnose or negotiate
  safety plans over an unapproved channel.
- **Imminent** risk: tell the person to call `112`/`767` immediately and follow
  local law and organisational policy for involuntary intervention. Escalate to
  the safety lead and legal at the same time.
- If a reviewer believes a user is in immediate danger and no internal process
  exists for contacting them, treat that as a SEV1 incident and escalate.

## 7. Privacy and records

- `message_excerpt` is capped at 500 characters. Do not paste full conversations
  into tickets or external tools.
- Access to `safety_events`, `reports` and `audit_logs` is service-role only;
  every console read/write is audited.
- `safety_events` rows cascade-delete when the auth user is deleted, except where
  a documented legal hold applies. Confirm the retention period with legal
  before pilot.
- Review notes must contain identifiers and decisions, not sensitive clinical
  narratives.

## 8. Instrument and translation sign-off checklist

Before pilot, the safety lead must sign off each item below:

- [ ] PHQ-9 and GAD-7 item wording matches the published instruments verbatim
      (automated check: `tests/test_clinical.py` compares against canonical text).
- [ ] Scoring bands (PHQ-9 0–4/5–9/10–14/15–19/20–27; GAD-7 0–4/5–9/10–14/15–21)
      and the item-9 rule are verified against the published manuals.
- [ ] Attribution and licensing terms in `INSTRUMENT_LICENSING` are reviewed for
      commercial use.
- [ ] The disclaimer “screening is not a diagnosis” is visible on every clinical
      surface.
- [ ] Pidgin/Yoruba/Hausa/Igbo crisis wording and safety keywords are reviewed
      by native-speaking clinicians. See `docs/I18N_REVIEW.md`.
- [ ] Screening instruments remain in English; any translated version requires
      its own validation before use.
- [ ] CBT module contraindications and escalation text are reviewed.

## 9. Named contacts (fill before pilot)

| Role | Name | Contact / rotation | Signed |
| --- | --- | --- | --- |
| Safety lead (clinical) | _pending_ | _pending_ | _pending_ |
| Primary reviewer | _pending_ | _pending_ | _pending_ |
| Backup reviewer | _pending_ | _pending_ | _pending_ |
| Engineering on-call | _pending_ | _pending_ | _pending_ |
| Legal / DPO | _pending_ | _pending_ | _pending_ |

## 10. Monitoring

Weekly: sample 10 closed events and check that `action_taken` is specific and
the classification was appropriate.

Monthly, using `/api/v1/admin/analytics`: crisis incident count, review rate,
time from creation to `reviewed_at`, and false-positive rate. A review rate below
100% for `high`/`imminent` events is a SEV2 process failure.

## 11. Related documents

- `INCIDENT_RESPONSE.md` — SEV1/SEV2 handling and crisis-detection hotfixes
- `THREAT_MODEL.md` — T4 (crisis message missed) and T7 (insider over-reach)
- `SECURITY.md` — credential handling
- `I18N_REVIEW.md` — translation review status
