"""Product analytics with explicit, testable definitions.

All metrics are computed from already-fetched rows so the definitions can be
unit-tested without a database. ``collect_metrics`` in the API layer fetches
rows with the service-role client (admin only) and calls
:func:`compute_metrics`.

Definitions
-----------
activation            share of new users who chatted AND journalled within 7 days
retention_d7 / d30    share of a cohort active on day 7 / day 30 (or later)
sessions_per_week     mean distinct active days per weekly-active user
mood_improvement      mean (last-week mood) minus mean (first-week mood)
crisis_incidents      count of safety events with severity high/imminent
nps                   (promoters - detractors) / respondents * 100
cost_per_active_user  estimated model spend / monthly active users
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from typing import Any

# Rough per-1k-token prices in USD. Overridable through config for reporting.
DEFAULT_INPUT_PRICE_PER_1K = 0.0001
DEFAULT_OUTPUT_PRICE_PER_1K = 0.0004


def _parse(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _day(value: datetime) -> str:
    return value.date().isoformat()


def _pct(numerator: float, denominator: float) -> float | None:
    if not denominator:
        return None
    return round(100.0 * numerator / denominator, 2)


def compute_metrics(
    *,
    users: Iterable[dict[str, Any]],
    chats: Iterable[dict[str, Any]],
    journal: Iterable[dict[str, Any]],
    safety_events: Iterable[dict[str, Any]],
    nps: Iterable[dict[str, Any]],
    token_usage: dict[str, int] | None = None,
    input_price_per_1k: float = DEFAULT_INPUT_PRICE_PER_1K,
    output_price_per_1k: float = DEFAULT_OUTPUT_PRICE_PER_1K,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    users = list(users)
    chats = list(chats)
    journal = list(journal)
    safety_events = list(safety_events)
    nps = list(nps)

    activity: dict[str, list[datetime]] = defaultdict(list)
    chat_activity: dict[str, list[datetime]] = defaultdict(list)
    journal_activity: dict[str, list[datetime]] = defaultdict(list)
    for row in chats:
        when = _parse(row.get("created_at"))
        if when and row.get("user_id"):
            activity[row["user_id"]].append(when)
            chat_activity[row["user_id"]].append(when)
    for row in journal:
        when = _parse(row.get("created_at") or row.get("entry_date"))
        if when and row.get("user_id"):
            activity[row["user_id"]].append(when)
            journal_activity[row["user_id"]].append(when)

    # --- Activation: chatted AND journalled within 7 days of signup ----------
    activated = 0
    eligible = 0
    for user in users:
        created = _parse(user.get("created_at"))
        uid = user.get("id")
        if not created or not uid:
            continue
        eligible += 1
        window_end = created + timedelta(days=7)
        chatted = any(created <= ts <= window_end for ts in chat_activity.get(uid, []))
        journalled = any(
            created <= ts <= window_end for ts in journal_activity.get(uid, [])
        )
        if chatted and journalled:
            activated += 1

    # --- Retention: cohorts by signup week ---------------------------------
    retention: dict[str, dict[str, Any]] = {}
    for offset in (7, 30):
        eligible_users = [
            u for u in users
            if (created := _parse(u.get("created_at"))) and created <= now - timedelta(days=offset)
        ]
        retained = 0
        for user in eligible_users:
            created = _parse(user.get("created_at"))
            assert created is not None
            threshold = created + timedelta(days=offset)
            if any(ts >= threshold for ts in activity.get(user.get("id"), [])):
                retained += 1
        retention[f"d{offset}"] = {
            "eligible": len(eligible_users),
            "retained": retained,
            "rate": _pct(retained, len(eligible_users)),
        }

    # --- Sessions per week --------------------------------------------------
    week_ago = now - timedelta(days=7)
    weekly_active = {
        uid for uid, stamps in activity.items() if any(ts >= week_ago for ts in stamps)
    }
    active_days: list[int] = []
    for uid in weekly_active:
        days = {_day(ts) for ts in activity[uid] if ts >= week_ago}
        active_days.append(len(days))
    sessions_per_week = (
        round(sum(active_days) / len(active_days), 2) if active_days else None
    )

    # --- Mood improvement ---------------------------------------------------
    def _mood_window(start: datetime, end: datetime) -> list[int]:
        scores: list[int] = []
        for row in journal:
            when = _parse(row.get("created_at") or row.get("entry_date"))
            score = row.get("mood_score")
            if when and isinstance(score, (int, float)) and start <= when < end:
                scores.append(int(score))
        return scores

    first_window = _mood_window(now - timedelta(days=60), now - timedelta(days=46))
    last_window = _mood_window(now - timedelta(days=14), now)
    mood_improvement = None
    if first_window and last_window:
        mood_improvement = round(
            sum(last_window) / len(last_window) - sum(first_window) / len(first_window), 2
        )

    # --- Crisis incidents ---------------------------------------------------
    crisis_incidents = sum(
        1 for event in safety_events
        if (event.get("severity") or "").lower() in {"high", "imminent"}
    )
    events_reviewed = sum(1 for event in safety_events if event.get("reviewed_at"))

    # --- NPS ----------------------------------------------------------------
    scores = [int(row["score"]) for row in nps if isinstance(row.get("score"), (int, float))]
    promoters = sum(1 for s in scores if s >= 9)
    detractors = sum(1 for s in scores if s <= 6)
    nps_value = (
        round(100.0 * (promoters - detractors) / len(scores), 1) if scores else None
    )

    # --- Cost per active user ----------------------------------------------
    month_ago = now - timedelta(days=30)
    monthly_active = {
        uid for uid, stamps in activity.items() if any(ts >= month_ago for ts in stamps)
    }
    usage = token_usage or {}
    input_tokens = int(usage.get("input_tokens", 0))
    output_tokens = int(usage.get("output_tokens", 0))
    estimated_spend = round(
        input_tokens / 1000 * input_price_per_1k
        + output_tokens / 1000 * output_price_per_1k,
        4,
    )
    cost_per_active_user = (
        round(estimated_spend / len(monthly_active), 4) if monthly_active else None
    )

    return {
        "generatedAt": now.isoformat(),
        "users": {
            "total": len(users),
            "monthlyActive": len(monthly_active),
            "weeklyActive": len(weekly_active),
        },
        "activation": {
            "rate": _pct(activated, eligible),
            "activated": activated,
            "eligible": eligible,
        },
        "retention": retention,
        "sessionsPerWeek": sessions_per_week,
        "moodImprovement": mood_improvement,
        "crisis": {
            "incidents": crisis_incidents,
            "reviewed": events_reviewed,
            "reviewRate": _pct(events_reviewed, len(safety_events)),
        },
        "nps": {"score": nps_value, "responses": len(scores)},
        "cost": {
            "estimatedSpendUsd": estimated_spend,
            "perActiveUserUsd": cost_per_active_user,
            "inputTokens": input_tokens,
            "outputTokens": output_tokens,
        },
    }
