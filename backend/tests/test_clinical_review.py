"""Clinical safety hand-off: PHQ-9 item 9 must reach the human review queue."""

from __future__ import annotations

from fastapi.testclient import TestClient

import main


def _answers(item9: int) -> list[int]:
    answers = [0] * 9
    answers[8] = item9
    return answers


def test_positive_self_harm_item_creates_a_review_event(
    authenticated_client: TestClient, monkeypatch
):
    events: list[tuple] = []
    monkeypatch.setattr(main, "save_assessment", lambda *a, **k: {})
    monkeypatch.setattr(
        main,
        "record_safety_event",
        lambda *args, **kwargs: events.append(args) or True,
    )
    monkeypatch.setattr(
        main,
        "get_emergency_resources",
        lambda _locale: {"contacts": [{"name": "MANI", "number": "08091116264"}]},
    )

    response = authenticated_client.post(
        "/api/v1/clinical/assessments",
        json={"instrument": "phq-9", "answers": _answers(1)},
    )

    assert response.status_code == 200
    result = response.json()["result"]
    assert result["flagged"] is True
    assert result["requiresHumanReview"] is True
    assert result["resources"][0]["number"] == "08091116264"
    assert len(events) == 1
    # (user_id, severity, detected_by, action_taken, excerpt, token)
    assert events[0][1:4] == ("high", "assessment", "phq9_self_harm_item_positive")


def test_negative_self_harm_item_creates_no_review_event(
    authenticated_client: TestClient, monkeypatch
):
    events: list[tuple] = []
    monkeypatch.setattr(main, "save_assessment", lambda *a, **k: {})
    monkeypatch.setattr(
        main,
        "record_safety_event",
        lambda *args, **kwargs: events.append(args) or True,
    )

    response = authenticated_client.post(
        "/api/v1/clinical/assessments",
        json={"instrument": "phq-9", "answers": _answers(0)},
    )

    assert response.status_code == 200
    assert response.json()["result"]["flagged"] is False
    assert events == []
