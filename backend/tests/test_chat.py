from __future__ import annotations

from fastapi.testclient import TestClient

import main


def _fake_ai_result():
    return {
        "reply": "I hear you. That sounds heavy.",
        "emotion_label": "sadness",
        "confidence": 0.91,
        "model": "test-model",
    }


def test_chat_happy_path(authenticated_client: TestClient, monkeypatch):
    async def fake_process(user_text, history=None):
        return _fake_ai_result()

    monkeypatch.setattr(main, "crisis_detection_agent", lambda _text: False)
    monkeypatch.setattr(main, "process_hybrid_ai", fake_process)
    monkeypatch.setattr(main, "_recent_history", lambda _user: [])
    monkeypatch.setattr(main, "save_chat_to_db", lambda *args, **kwargs: True)

    response = authenticated_client.post(
        "/chat", json={"message": "I feel really low today"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["reply"] == "I hear you. That sounds heavy."
    assert body["emotion"] == "sadness"
    assert body["is_emergency"] is False


def test_chat_crisis_path(authenticated_client: TestClient, monkeypatch):
    monkeypatch.setattr(main, "crisis_detection_agent", lambda _text: True)
    monkeypatch.setattr(
        main,
        "get_emergency_resources",
        lambda language="en-NG": {
            "message": "Please reach out for help now.",
            "contacts": [{"name": "Test line", "number": "112"}],
        },
    )
    monkeypatch.setattr(main, "record_safety_event", lambda *args, **kwargs: True)

    response = authenticated_client.post(
        "/chat", json={"message": "I want to end my life"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["is_emergency"] is True
    assert body["emotion"] == "crisis"
    assert body["resources"][0]["number"] == "112"


def test_chat_rejects_empty_message(authenticated_client: TestClient):
    response = authenticated_client.post("/chat", json={"message": ""})
    assert response.status_code == 422


def test_chat_rejects_oversized_message(authenticated_client: TestClient):
    response = authenticated_client.post("/chat", json={"message": "x" * 5000})
    assert response.status_code == 422


def test_rate_limit(authenticated_client: TestClient, monkeypatch):
    from core.rate_limit import InMemoryRateLimiter

    async def fake_process(user_text, history=None):
        return _fake_ai_result()

    monkeypatch.setattr(main, "crisis_detection_agent", lambda _text: False)
    monkeypatch.setattr(main, "process_hybrid_ai", fake_process)
    monkeypatch.setattr(main, "_recent_history", lambda _user: [])
    monkeypatch.setattr(main, "save_chat_to_db", lambda *args, **kwargs: True)
    monkeypatch.setattr(main, "rate_limiter", InMemoryRateLimiter(1))

    assert (
        authenticated_client.post("/chat", json={"message": "hello"}).status_code
        == 200
    )
    second = authenticated_client.post("/chat", json={"message": "hello again"})
    assert second.status_code == 429
    assert second.headers.get("retry-after")
