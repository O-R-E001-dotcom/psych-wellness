# Incident response plan

## Severity

| Sev | Definition | Response | Examples |
| --- | --- | --- | --- |
| SEV1 | Active harm or critical data exposure | Page on-call now, 15-min updates | Cross-user data leak, crisis messages not detected at scale, service-role key leaked |
| SEV2 | Major function down or suspected breach | Acknowledge in 30 min | API down, streaming broken for all users, provider outage with no fallback |
| SEV3 | Degraded or limited impact | Next business day | Slow replies, one locale broken, admin console error |
| SEV4 | Cosmetic / single user | Backlog | Copy issue, one stuck account |

## Roles

- **Incident commander (IC)** – owns decisions and the timeline.
- **Comms lead** – user-facing updates and status page.
- **Tech lead** – diagnosis and remediation.
- **Safety lead (clinical)** – decides whether affected users need outreach,
  especially when crisis detection or clinician reports are implicated.

One person may hold more than one role at SEV3/SEV4.

## First 15 minutes

1. Acknowledge the page and open an incident channel.
2. Assign IC and severity.
3. Capture what is known: user impact, start time, affected environment.
4. **Contain before diagnosing**: rotate exposed keys, revoke clinician share
   codes (`update clinician_links set status='revoked'`), pause deploys, and if
   data may be exposed, put the edge proxy in maintenance mode.
5. Start the timeline log with UTC timestamps.

## Playbooks

### Suspected data exposure

1. Identify the vector from `audit_logs` (`action`, `user_id`, `metadata`) and
   provider logs (identifiers only, never message text).
2. Rotate `SUPABASE_SERVICE_ROLE_KEY`, anon key and provider keys; redeploy.
3. Revoke active clinician shares and re-issue only after review.
4. Determine the affected user set and legal/notification obligations (NDPA
   2019 in Nigeria).
5. Notify affected users with what happened, what data, and what we changed.

### Crisis-detection failure

1. Confirm with a reproduction using the reported phrasing.
2. Add the pattern to `core/safety.py`, with a test in `tests/test_safety.py`.
3. Deploy the hotfix; verify via `/api/v1/chat/stream` that resources are
   returned.
4. Safety lead reviews `safety_events` from the affected window, including
   sessions that were **not** flagged, and decides on outreach.
5. Post-incident: expand the evaluation set; consider model-assisted detection.

### Provider outage

1. Confirm via `/api/v1/admin/model-quality` (provider mix and latency) and
   provider status pages.
2. Fallback is automatic (Gemini → OpenAI). If both are down, users receive the
   static holding reply; do **not** disable crisis detection.
3. If the outage is prolonged, post a status update and extend `LLM_TIMEOUT_SECONDS`
   only after checking user-facing latency.

### Admin or clinician credential compromise

1. Disable the account in Supabase Auth.
2. Pull `audit_logs` for that user and enumerate every report/read.
3. Revoke all `clinician_links` created by that account.
4. Notify the subjects of any report that was read.

## Communication

- Status page updated at 30 minutes for SEV1/2 and every hour after.
- User emails for data incidents are reviewed by the safety lead and legal.
- Internal updates are factual: what is known, what is being done, next update
  time. No speculation about cause.

## Post-incident review

Within five business days:

1. Blameless timeline and root cause.
2. What detection worked or failed, and how long each phase took.
3. Action items with owners and due dates, tracked as issues.
4. Update `docs/THREAT_MODEL.md`, tests and runbooks.

## Contacts

| Role | Contact |
| --- | --- |
| On-call engineer | Pager rotation |
| Safety lead | Clinical rota |
| Security | `security@soulsync.example` |
| Supabase support | Dashboard → Support |
| Legal / DPO | Named in the privacy policy |
