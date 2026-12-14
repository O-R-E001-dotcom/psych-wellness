"""Audit logging for sensitive-data access.

``audit_logs`` has no user-facing RLS policy, so only the service-role client
can read it. Every clinician report view, admin console action, export and
account deletion writes an entry here. Failures are swallowed and logged: an
audit write must never break a user-facing request, but it is surfaced in
application logs so alerting can catch it.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

SENSITIVE_ACTIONS = {
    "account.export",
    "account.delete",
    "admin.safety_events.list",
    "admin.safety_event.review",
    "admin.resources.write",
    "admin.analytics.read",
    "admin.observability.read",
    "clinician.report.read",
    "clinician.share.create",
    "clinician.share.revoke",
    "clinician.referral.create",
    "chat.injection_suspected",
}


def log_audit(
    admin_client_factory,
    *,
    actor_id: str | None,
    action: str,
    resource: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> bool:
    """Write one audit row. ``admin_client_factory`` returns the service client."""

    try:
        client = admin_client_factory()
        client.table("audit_logs").insert(
            {
                "user_id": actor_id,
                "action": action,
                "resource": resource,
                "metadata": metadata or {},
            }
        ).execute()
        return True
    except Exception:
        logger.exception("Audit write failed for action=%s", action)
        return False
