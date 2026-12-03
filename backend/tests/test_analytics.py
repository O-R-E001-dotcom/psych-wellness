from __future__ import annotations

from datetime import UTC, datetime, timedelta

from core.analytics import compute_metrics

NOW = datetime(2026, 12, 3, tzinfo=UTC)


def _build_rows():
    users = [
        {"id": "u1", "created_at": (NOW - timedelta(days=40)).isoformat()},
        {"id": "u2", "created_at": (NOW - timedelta(days=40)).isoformat()},
        {"id": "u3", "created_at": (NOW - timedelta(days=3)).isoformat()},
    ]
    chats = [
        {"user_id": "u1", "created_at": (NOW - timedelta(days=2)).isoformat()},
        {"user_id": "u1", "created_at": (NOW - timedelta(days=39)).isoformat()},
        {"user_id": "u2", "created_at": (NOW - timedelta(days=1)).isoformat()},
        {"user_id": "u3", "created_at": (NOW - timedelta(days=2)).isoformat()},
    ]
    journal = [
        {"user_id": "u1", "mood_score": 7, "created_at": (NOW - timedelta(days=2)).isoformat()},
        {"user_id": "u1", "mood_score": 4, "created_at": (NOW - timedelta(days=50)).isoformat()},
        {"user_id": "u2", "mood_score": 5, "created_at": (NOW - timedelta(days=1)).isoformat()},
        {"user_id": "u3", "mood_score": 6, "created_at": (NOW - timedelta(days=2)).isoformat()},
    ]
    safety_events = [
        {"user_id": "u2", "severity": "high", "reviewed_at": NOW.isoformat()},
        {"user_id": "u2", "severity": "low", "reviewed_at": None},
    ]
    nps = [{"score": 10}, {"score": 9}, {"score": 4}]
    return users, chats, journal, safety_events, nps


def test_activation_rate_counts_users_who_chat_and_journal():
    users, chats, journal, safety_events, nps = _build_rows()
    metrics = compute_metrics(
        users=users,
        chats=chats,
        journal=journal,
        safety_events=safety_events,
        nps=nps,
        now=NOW,
    )
    # u1 and u2 signed up 40 days ago, so their activity is outside the window;
    # u3 signed up 3 days ago and both chatted and journalled.
    assert metrics["activation"]["eligible"] == 3
    assert metrics["activation"]["activated"] == 1
    assert metrics["activation"]["rate"] == 33.33


def test_retention_cohorts():
    users, chats, journal, safety_events, nps = _build_rows()
    metrics = compute_metrics(
        users=users, chats=chats, journal=journal,
        safety_events=safety_events, nps=nps, now=NOW,
    )
    assert metrics["retention"]["d7"]["eligible"] >= 1
    assert metrics["retention"]["d30"]["eligible"] >= 1


def test_sessions_per_week_and_mood_improvement():
    users, chats, journal, safety_events, nps = _build_rows()
    metrics = compute_metrics(
        users=users, chats=chats, journal=journal,
        safety_events=safety_events, nps=nps, now=NOW,
    )
    assert metrics["sessionsPerWeek"] is not None
    assert metrics["moodImprovement"] is not None


def test_crisis_and_nps_metrics():
    users, chats, journal, safety_events, nps = _build_rows()
    metrics = compute_metrics(
        users=users, chats=chats, journal=journal,
        safety_events=safety_events, nps=nps, now=NOW,
    )
    assert metrics["crisis"]["incidents"] == 1
    assert metrics["crisis"]["reviewed"] == 1
    # promoters 2, detractors 1 of 3 -> +33.3
    assert metrics["nps"]["score"] == 33.3


def test_cost_per_active_user():
    users, chats, journal, safety_events, nps = _build_rows()
    metrics = compute_metrics(
        users=users, chats=chats, journal=journal,
        safety_events=safety_events, nps=nps,
        token_usage={"input_tokens": 100_000, "output_tokens": 50_000},
        input_price_per_1k=0.001, output_price_per_1k=0.002,
        now=NOW,
    )
    # 100 * 0.001 + 50 * 0.002 = 0.20
    assert metrics["cost"]["estimatedSpendUsd"] == 0.2
    assert metrics["cost"]["perActiveUserUsd"] is not None


def test_empty_dataset_returns_nulls_not_crashes():
    metrics = compute_metrics(
        users=[], chats=[], journal=[], safety_events=[], nps=[], now=NOW
    )
    assert metrics["activation"]["rate"] is None
    assert metrics["nps"]["score"] is None
    assert metrics["cost"]["perActiveUserUsd"] is None
