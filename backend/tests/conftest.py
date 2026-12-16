from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

# Configure a harmless test environment before importing the app.
os.environ.setdefault("SUPABASE_URL", "https://test.supabase.co")
os.environ.setdefault("SUPABASE_ANON_KEY", "test-anon-key")
os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "test-service-role-key")
os.environ.setdefault("GEMINI_API_KEY", "test-gemini-key")
os.environ.setdefault("EMOTION_MODEL_DIR", str(BACKEND_DIR / "models" / "emotion"))
os.environ.setdefault("RATE_LIMIT_PER_MINUTE", "100")

from fastapi.testclient import TestClient

from core.rate_limit import InMemoryRateLimiter
from main import AuthUser, app, get_current_user

TEST_USER = AuthUser(
    id="00000000-0000-0000-0000-000000000001",
    token="test-access-token",
)


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture()
def authenticated_client(client, monkeypatch):
    async def override_user() -> AuthUser:
        return TEST_USER

    async def noop_memory(_user, _message):
        return "", []

    async def noop_roll(_user):
        return None

    app.dependency_overrides[get_current_user] = override_user
    monkeypatch.setattr("main.rate_limiter", InMemoryRateLimiter(1000))
    # Memory and analytics side channels hit Supabase; stub them for unit tests.
    monkeypatch.setattr("main._load_memory", noop_memory)
    monkeypatch.setattr("main._maybe_roll_summary", noop_roll)
    monkeypatch.setattr("main.save_analytics_event", lambda *a, **k: True)
    yield client
    app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture()
def project_root() -> Path:
    return PROJECT_ROOT


@pytest.fixture(autouse=True)
def no_outbox_network(monkeypatch):
    """Keep tests offline: fall back to plain BackgroundTasks."""

    monkeypatch.setattr("core.outbox.enqueue_job", lambda *a, **k: False)
