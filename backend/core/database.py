"""Supabase access.

Two clients are used deliberately:

* ``get_user_client(token)`` uses the public anon key plus the caller's JWT,
  so Postgres Row-Level Security is enforced for every user request.
* ``get_admin_client()`` uses the service-role key and is reserved for
  administrative work such as validating a JWT or deleting an account.

Never use the admin client for ordinary user reads/writes.
"""

from __future__ import annotations

import logging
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


def save_chat_to_db(
    user_id: str,
    message: str,
    response: str,
    emotion: str,
    confidence: float | None = None,
    model: str | None = None,
    access_token: str | None = None,
) -> bool:
    """Persist one chat turn. Uses the user's JWT when available."""

    try:
        client = (
            get_user_client(access_token) if access_token else get_admin_client()
        )
        data: dict[str, Any] = {
            "user_id": user_id,
            "user_message": message,
            "ai_response": response,
            "emotion": emotion,
            "confidence": confidence,
            "model": model,
        }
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
        client = (
            get_user_client(access_token) if access_token else get_admin_client()
        )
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
        client = (
            get_user_client(access_token) if access_token else get_admin_client()
        )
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
