"""Supabase access.

Two clients are used deliberately:

* ``get_user_client(token)`` uses the public anon key plus the caller's JWT,
  so Postgres Row-Level Security is enforced for every user request.
* ``get_admin_client()`` uses the service-role key and is reserved for
  administrative work such as validating a JWT, deleting an account, or
  serving the clinician and admin consoles.

Never use the admin client for ordinary user reads/writes.
"""

from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from supabase import Client, create_client

from .config import (
    SUPABASE_ANON_KEY,
    SUPABASE_SERVICE_ROLE_KEY,
    SUPABASE_URL,
)

logger = logging.getLogger(__name__)

_admin_client: Client | None = None


def get_admin_client() -> Client:
    """Return the service-role client (bypasses RLS). Use sparingly."""

    global _admin_client
    if _admin_client is None:
        if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
            raise RuntimeError(
                "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required "
                "for administrative operations."
            )
        _admin_client = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)
    return _admin_client


def get_user_client(access_token: str) -> Client:
    """Return a Supabase client scoped to the caller's JWT.

    PostgREST applies the ``Authorization: Bearer <token>`` header, which is
    what makes RLS policies evaluate ``auth.uid()`` correctly.
    """

    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_ANON_KEY are required for user operations."
        )
    client = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)
    client.postgrest.auth(access_token)
    return client


def _client_for(access_token: str | None) -> Client:
    return get_user_client(access_token) if access_token else get_admin_client()


# ---------------------------------------------------------------------------
# Chat, safety and feedback
# ---------------------------------------------------------------------------
def save_chat_to_db(
    user_id: str,
    message: str,
    response: str,
    emotion: str,
    confidence: float | None = None,
    model: str | None = None,
    access_token: str | None = None,
    locale: str | None = None,
    latency_ms: int | None = None,
) -> bool:
    """Persist one chat turn. Uses the user's JWT when available."""

    try:
        client = _client_for(access_token)
        data: dict[str, Any] = {
            "user_id": user_id,
            "user_message": message,
            "ai_response": response,
            "emotion": emotion,
            "confidence": confidence,
            "model": model,
        }
        if locale:
            data["locale"] = locale
        if latency_ms is not None:
            data["latency_ms"] = latency_ms
        client.table("chat_history").insert(data).execute()
        return True
    except Exception:
        # Log the failure, never the message contents.
        logger.exception("Failed to save chat turn for user_id=%s", user_id)
        return False


def record_safety_event(
    user_id: str,
    severity: str,
    detected_by: str,
    action_taken: str,
    message_excerpt: str | None = None,
    access_token: str | None = None,
) -> bool:
    """Record a crisis/safety event for audit and human review."""

    try:
        client = _client_for(access_token)
        client.table("safety_events").insert(
            {
                "user_id": user_id,
                "severity": severity,
                "detected_by": detected_by,
                "action_taken": action_taken,
                "message_excerpt": (message_excerpt or "")[:500] or None,
            }
        ).execute()
        return True
    except Exception:
        logger.exception("Failed to record safety event for user_id=%s", user_id)
        return False


def save_feedback(
    user_id: str,
    rating: int,
    chat_id: str | None = None,
    reason: str | None = None,
    access_token: str | None = None,
) -> bool:
    try:
        client = _client_for(access_token)
        client.table("feedback").insert(
            {
                "user_id": user_id,
                "chat_id": chat_id,
                "rating": rating,
                "reason": reason,
            }
        ).execute()
        return True
    except Exception:
        logger.exception("Failed to save feedback for user_id=%s", user_id)
        return False


def save_analytics_event(
    name: str,
    properties: dict[str, Any] | None = None,
    user_id: str | None = None,
    access_token: str | None = None,
) -> bool:
    try:
        client = _client_for(access_token)
        client.table("analytics_events").insert(
            {"name": name, "properties": properties or {}, "user_id": user_id}
        ).execute()
        return True
    except Exception:
        logger.exception("Failed to save analytics event %s", name)
        return False


# ---------------------------------------------------------------------------
# Memory and preferences
# ---------------------------------------------------------------------------
def load_user_preferences(user_id: str, access_token: str | None = None) -> dict[str, Any]:
    try:
        response = (
            _client_for(access_token)
            .table("user_preferences")
            .select("locale, response_style, tone, topics, display_name")
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        return (response.data or [{}])[0]
    except Exception:
        logger.exception("Failed to load preferences for user_id=%s", user_id)
        return {}


def save_user_preferences(
    user_id: str, preferences: dict[str, Any], access_token: str | None = None
) -> dict[str, Any] | None:
    try:
        payload = {"user_id": user_id, **preferences}
        response = (
            _client_for(access_token)
            .table("user_preferences")
            .upsert(payload, on_conflict="user_id")
            .execute()
        )
        return (response.data or [None])[0]
    except Exception:
        logger.exception("Failed to save preferences for user_id=%s", user_id)
        return None


def load_memory_summary(user_id: str, access_token: str | None = None) -> dict[str, Any] | None:
    try:
        response = (
            _client_for(access_token)
            .table("memory_summaries")
            .select("summary, turns_covered, updated_at")
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        return (response.data or [None])[0]
    except Exception:
        logger.exception("Failed to load memory summary for user_id=%s", user_id)
        return None


def save_memory_summary(
    user_id: str, summary: str, turns_covered: int, access_token: str | None = None
) -> bool:
    try:
        _client_for(access_token).table("memory_summaries").upsert(
            {
                "user_id": user_id,
                "summary": summary,
                "turns_covered": turns_covered,
                "updated_at": datetime.now(UTC).isoformat(),
            },
            on_conflict="user_id",
        ).execute()
        return True
    except Exception:
        logger.exception("Failed to save memory summary for user_id=%s", user_id)
        return False


def load_chat_turns(
    user_id: str, limit: int = 20, access_token: str | None = None
) -> list[dict[str, Any]]:
    try:
        response = (
            _client_for(access_token)
            .table("chat_history")
            .select("user_message, ai_response, created_at")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return list(reversed(response.data or []))
    except Exception:
        logger.exception("Failed to load chat turns for user_id=%s", user_id)
        return []


# ---------------------------------------------------------------------------
# Clinical: assessments, plans, module progress
# ---------------------------------------------------------------------------
def save_assessment(
    user_id: str,
    instrument: str,
    answers: list[int],
    score: int,
    severity: str,
    flagged: bool,
    access_token: str | None = None,
) -> dict[str, Any] | None:
    try:
        response = (
            _client_for(access_token)
            .table("assessments")
            .insert(
                {
                    "user_id": user_id,
                    "instrument": instrument,
                    "answers": answers,
                    "score": score,
                    "severity": severity,
                    "flagged": flagged,
                }
            )
            .execute()
        )
        return (response.data or [None])[0]
    except Exception:
        logger.exception("Failed to save assessment for user_id=%s", user_id)
        return None


def load_assessments(
    user_id: str, limit: int = 50, access_token: str | None = None
) -> list[dict[str, Any]]:
    try:
        response = (
            _client_for(access_token)
            .table("assessments")
            .select("instrument, score, severity, flagged, created_at")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return list(response.data or [])
    except Exception:
        logger.exception("Failed to load assessments for user_id=%s", user_id)
        return []


def save_care_plan(
    user_id: str, plan: dict[str, Any], access_token: str | None = None
) -> dict[str, Any] | None:
    try:
        (
            _client_for(access_token)
            .table("care_plans")
            .update({"active": False})
            .eq("user_id", user_id)
            .eq("active", True)
            .execute()
        )
        response = (
            _client_for(access_token)
            .table("care_plans")
            .insert({"user_id": user_id, "plan": plan, "active": True})
            .execute()
        )
        return (response.data or [None])[0]
    except Exception:
        logger.exception("Failed to save care plan for user_id=%s", user_id)
        return None


def load_care_plan(
    user_id: str, access_token: str | None = None
) -> dict[str, Any] | None:
    try:
        response = (
            _client_for(access_token)
            .table("care_plans")
            .select("plan, created_at")
            .eq("user_id", user_id)
            .eq("active", True)
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        )
        return (response.data or [None])[0]
    except Exception:
        logger.exception("Failed to load care plan for user_id=%s", user_id)
        return None


def upsert_module_progress(
    user_id: str,
    module_id: str,
    status: str,
    steps_completed: list[int],
    access_token: str | None = None,
) -> dict[str, Any] | None:
    try:
        response = (
            _client_for(access_token)
            .table("module_progress")
            .upsert(
                {
                    "user_id": user_id,
                    "module_id": module_id,
                    "status": status,
                    "steps_completed": steps_completed,
                    "updated_at": datetime.now(UTC).isoformat(),
                },
                on_conflict="user_id,module_id",
            )
            .execute()
        )
        return (response.data or [None])[0]
    except Exception:
        logger.exception("Failed to save module progress for user_id=%s", user_id)
        return None


def load_module_progress(
    user_id: str, access_token: str | None = None
) -> list[dict[str, Any]]:
    try:
        response = (
            _client_for(access_token)
            .table("module_progress")
            .select("module_id, status, steps_completed, updated_at")
            .eq("user_id", user_id)
            .execute()
        )
        return list(response.data or [])
    except Exception:
        logger.exception("Failed to load module progress for user_id=%s", user_id)
        return []


# ---------------------------------------------------------------------------
# Clinician workflow: consent-based sharing, referrals, reports
# ---------------------------------------------------------------------------
def _share_code_hash(code: str) -> str:
    """Digest used for share-code lookups.

    Only this digest is stored; the raw code is shown to the user once. A
    database leak therefore cannot be used to open someone else's report.
    """

    return hashlib.sha256(code.strip().encode("utf-8")).hexdigest()


def create_clinician_share(
    user_id: str,
    clinician_email: str,
    scopes: list[str],
    expires_in_days: int = 14,
    access_token: str | None = None,
) -> dict[str, Any] | None:
    code = secrets.token_urlsafe(12)
    expires_at = (datetime.now(UTC) + timedelta(days=expires_in_days)).isoformat()
    try:
        response = (
            _client_for(access_token)
            .table("clinician_links")
            .insert(
                {
                    "user_id": user_id,
                    "code_hash": _share_code_hash(code),
                    "clinician_email": clinician_email.lower(),
                    "scopes": scopes,
                    "status": "active",
                    "expires_at": expires_at,
                }
            )
            .execute()
        )
        created = (response.data or [None])[0]
        if created is not None:
            # Return the raw code once for display; it is never persisted.
            created["code"] = code
        return created
    except Exception:
        logger.exception("Failed to create clinician share for user_id=%s", user_id)
        return None


def list_clinician_shares(
    user_id: str, access_token: str | None = None
) -> list[dict[str, Any]]:
    try:
        response = (
            _client_for(access_token)
            .table("clinician_links")
            .select("id, clinician_email, scopes, status, expires_at, created_at")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .execute()
        )
        return list(response.data or [])
    except Exception:
        logger.exception("Failed to list clinician shares for user_id=%s", user_id)
        return []


def revoke_clinician_share(
    user_id: str, share_id: str, access_token: str | None = None
) -> bool:
    try:
        (
            _client_for(access_token)
            .table("clinician_links")
            .update({"status": "revoked"})
            .eq("id", share_id)
            .eq("user_id", user_id)
            .execute()
        )
        return True
    except Exception:
        logger.exception("Failed to revoke clinician share %s", share_id)
        return False


def get_clinician_share(code: str) -> dict[str, Any] | None:
    """Service-role lookup used by the clinician report endpoint."""

    if not code:
        return None
    try:
        response = (
            get_admin_client()
            .table("clinician_links")
            .select(
                "id, user_id, clinician_email, scopes, status, expires_at, created_at"
            )
            .eq("code_hash", _share_code_hash(code))
            .limit(1)
            .execute()
        )
        return (response.data or [None])[0]
    except Exception:
        logger.exception("Failed to look up clinician share")
        return None


def create_referral(
    user_id: str,
    clinician_email: str,
    reason: str,
    urgency: str,
    access_token: str | None = None,
) -> dict[str, Any] | None:
    try:
        response = (
            _client_for(access_token)
            .table("referrals")
            .insert(
                {
                    "user_id": user_id,
                    "clinician_email": clinician_email.lower(),
                    "reason": reason,
                    "urgency": urgency,
                    "status": "requested",
                }
            )
            .execute()
        )
        return (response.data or [None])[0]
    except Exception:
        logger.exception("Failed to create referral for user_id=%s", user_id)
        return None


def list_referrals(
    user_id: str, access_token: str | None = None
) -> list[dict[str, Any]]:
    try:
        response = (
            _client_for(access_token)
            .table("referrals")
            .select("id, clinician_email, reason, urgency, status, created_at")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .execute()
        )
        return list(response.data or [])
    except Exception:
        logger.exception("Failed to list referrals for user_id=%s", user_id)
        return []


def record_report(
    user_id: str, share_id: str | None, payload: dict[str, Any]
) -> None:
    try:
        get_admin_client().table("reports").insert(
            {"user_id": user_id, "share_id": share_id, "payload": payload}
        ).execute()
    except Exception:
        logger.exception("Failed to record generated report")


# ---------------------------------------------------------------------------
# Admin reads (service role; every call must be audited by the caller)
# ---------------------------------------------------------------------------
def admin_rows(table: str, limit: int = 200, order_by: str = "created_at") -> list[dict[str, Any]]:
    try:
        response = (
            get_admin_client()
            .table(table)
            .select("*")
            .order(order_by, desc=True)
            .limit(limit)
            .execute()
        )
        return list(response.data or [])
    except Exception:
        logger.exception("Admin read failed for table=%s", table)
        return []


def admin_safety_events_rows(
    status: str = "open", limit: int = 100
) -> list[dict[str, Any]]:
    """Review queue read: projection, ordering, filtering and limit in SQL.

    Filtering before the limit means an ``open`` queue of 25 always returns up
    to 25 *open* events, rather than 25 rows of which some were reviewed.
    """

    columns = (
        "id, user_id, severity, detected_by, action_taken, "
        "message_excerpt, reviewed_at, reviewer_id, created_at"
    )
    try:
        query = (
            get_admin_client()
            .table("safety_events")
            .select(columns)
            .order("created_at", desc=True)
            .limit(limit)
        )
        if status == "open":
            query = query.is_("reviewed_at", None)
        elif status == "reviewed":
            query = query.not_.is_("reviewed_at", None)
        response = query.execute()
        return list(response.data or [])
    except Exception:
        logger.exception("Safety-event queue read failed for status=%s", status)
        return []


def subject_rows(
    table: str,
    subject_id: str,
    *,
    columns: str,
    limit: int = 200,
) -> list[dict[str, Any]]:
    """Service-role read scoped to one subject (consent-based clinician report).

    The filter is applied in the query so the database returns only that
    subject's rows; never fetch a whole table and filter in Python.
    """

    if not subject_id:
        return []
    try:
        response = (
            get_admin_client()
            .table(table)
            .select(columns)
            .eq("user_id", subject_id)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return list(response.data or [])
    except Exception:
        logger.exception("Subject-scoped read failed for table=%s", table)
        return []


def admin_scoped_rows(
    table: str,
    *,
    columns: str,
    limit: int,
    since: str | None = None,
    order_by: str = "created_at",
) -> list[dict[str, Any]]:
    """Service-role read that projects columns and bounds rows in the query.

    Admin consoles must never ``select("*")``: message and journal bodies do
    not belong in analytics payloads. ``since`` is an inclusive lower bound
    applied by the database, not a filter over rows already in memory.
    """

    try:
        query = (
            get_admin_client()
            .table(table)
            .select(columns)
            .order(order_by, desc=True)
            .limit(limit)
        )
        if since:
            query = query.gte(order_by, since)
        response = query.execute()
        return list(response.data or [])
    except Exception:
        logger.exception("Scoped admin read failed for table=%s", table)
        return []


def admin_update(table: str, row_id: str, values: dict[str, Any]) -> bool:
    try:
        get_admin_client().table(table).update(values).eq("id", row_id).execute()
        return True
    except Exception:
        logger.exception("Admin update failed for table=%s", table)
        return False


def admin_insert(table: str, values: dict[str, Any]) -> dict[str, Any] | None:
    try:
        response = get_admin_client().table(table).insert(values).execute()
        return (response.data or [None])[0]
    except Exception:
        logger.exception("Admin insert failed for table=%s", table)
        return None


def admin_select_one(table: str, column: str, value: str) -> dict[str, Any] | None:
    try:
        response = (
            get_admin_client()
            .table(table)
            .select("*")
            .eq(column, value)
            .limit(1)
            .execute()
        )
        return (response.data or [None])[0]
    except Exception:
        logger.exception("Admin lookup failed for table=%s", table)
        return None
