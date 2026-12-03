from __future__ import annotations

from fastapi.testclient import TestClient


def test_health(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_root(client: TestClient):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["service"] == "SoulSync AI"


def test_chat_requires_auth(client: TestClient):
    response = client.post("/chat", json={"message": "hello"})
    assert response.status_code == 401


def test_history_requires_auth(client: TestClient):
    response = client.get("/chat/history")
    assert response.status_code == 401


def test_ready_checks_model(client: TestClient):
    response = client.get("/ready")
    # The local model exists in development; in CI the endpoint may return 503
    # if the model has not been downloaded. Both are valid, but the response
    # must be a controlled status, not a crash.
    assert response.status_code in (200, 503)
