from __future__ import annotations

from fastapi.testclient import TestClient


def test_journal_rejects_out_of_range_mood(authenticated_client: TestClient):
    response = authenticated_client.post(
        "/api/v1/journal", json={"entry": "Grateful for today", "mood_score": 11}
    )
    assert response.status_code == 422


def test_journal_rejects_empty_entry(authenticated_client: TestClient):
    response = authenticated_client.post(
        "/api/v1/journal", json={"entry": "   ", "mood_score": 5}
    )
    assert response.status_code == 422


def test_consent_requires_version(authenticated_client: TestClient):
    response = authenticated_client.post("/api/v1/consent", json={"method": "web"})
    assert response.status_code == 422


def test_feedback_rating_is_constrained(authenticated_client: TestClient):
    response = authenticated_client.post("/api/v1/feedback", json={"rating": 0})
    assert response.status_code == 422
