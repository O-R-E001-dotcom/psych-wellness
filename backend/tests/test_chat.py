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
    async def fake_process(user_text, history=None, **_kwargs):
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

    async def fake_process(user_text, history=None, **_kwargs):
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


def test_stream_emits_meta_delta_and_done(authenticated_client: TestClient, monkeypatch):
    async def fake_classify(_text, _locale=None):
        return "sadness", 0.88

    async def fake_stream(_text, **_kwargs):
        yield {"type": "delta", "text": "I hear "}
        yield {"type": "delta", "text": "you."}
        yield {"type": "done", "provider": "gemini", "model": "gemini-2.5-flash"}

    monkeypatch.setattr(main, "crisis_detection_agent", lambda _text: False)
    monkeypatch.setattr(main, "classify_emotion", fake_classify)
    monkeypatch.setattr(main, "stream_hybrid_ai", fake_stream)
    monkeypatch.setattr(main, "save_chat_to_db", lambda *args, **kwargs: True)

    response = authenticated_client.post(
        "/api/v1/chat/stream", json={"message": "hello", "locale": "pcm"}
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    body = response.text
    assert "event: meta" in body
    assert "event: delta" in body
    assert "I hear " in body
    assert "you." in body
    assert "event: done" in body


def test_stream_crisis_path_returns_resources(authenticated_client: TestClient, monkeypatch):
    monkeypatch.setattr(main, "crisis_detection_agent", lambda _text: True)
    monkeypatch.setattr(main, "record_safety_event", lambda *args, **kwargs: True)

    response = authenticated_client.post(
        "/api/v1/chat/stream", json={"message": "I want to die", "locale": "ig"}
    )
    assert response.status_code == 200
    assert "event: resources" in response.text
    assert "is_emergency" in response.text
