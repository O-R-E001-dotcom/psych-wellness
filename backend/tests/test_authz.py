from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from core import database
from core.rate_limit import InMemoryRateLimiter
from main import (
    MODEL_HEALTH_WINDOW_DAYS,
    AuthUser,
    _share_expired,
    app,
    get_current_user,
)

CALLER = AuthUser(
    id="00000000-0000-0000-0000-000000000001",
    token="test-access-token",
)
SUBJECT_ID = "00000000-0000-0000-0000-0000000000aa"

ADMIN_READS = [
    "/api/v1/admin/safety-events",
    "/api/v1/admin/crisis-resources",
    "/api/v1/admin/model-quality",
    "/api/v1/admin/analytics",
    "/api/v1/admin/observability",
]

ADMIN_WRITES = [
    ("/api/v1/admin/safety-events/evt-1/review", {"notes": "reviewed"}),
    ("/api/v1/admin/crisis-resources", {"name": "Helpline", "number": "112"}),
]


@pytest.fixture()
def login(client, monkeypatch):
    """Override the caller's role without touching Supabase."""

    def _login(role: str, email: str | None = "clinician@example.com"):
        async def override_user() -> AuthUser:
            return CALLER

        app.dependency_overrides[get_current_user] = override_user
        monkeypatch.setattr("main.rate_limiter", InMemoryRateLimiter(1000))
        monkeypatch.setattr("main._profile_role", lambda _user: role)
        monkeypatch.setattr("main._email_for", lambda _user: email)
        monkeypatch.setattr("main._audit", lambda *a, **k: None)
        return client

    yield _login
    app.dependency_overrides.pop(get_current_user, None)


def _forbid_db(monkeypatch):
    def _boom(*_args, **_kwargs):
        raise AssertionError("database access happened before the role check")

    monkeypatch.setattr("main.admin_rows", _boom)
    monkeypatch.setattr("main.admin_safety_events_rows", _boom)
    monkeypatch.setattr("main.admin_scoped_rows", _boom)
    monkeypatch.setattr("main.admin_update", _boom)
    monkeypatch.setattr("main.admin_insert", _boom)
    monkeypatch.setattr("main.subject_rows", _boom)
    monkeypatch.setattr("main.get_clinician_share", _boom)


def _share(**overrides) -> dict:
    share = {
        "id": "share-1",
        "user_id": SUBJECT_ID,
        "clinician_email": "clinician@example.com",
        "scopes": ["summary", "assessments", "mood"],
        "status": "active",
        "expires_at": (datetime.now(UTC) + timedelta(days=7)).isoformat(),
    }
    share.update(overrides)
    return share


# ---------------------------------------------------------------------------
# Admin console authorisation
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("path", ADMIN_READS)
def test_plain_user_cannot_read_admin_console(login, monkeypatch, path):
    _forbid_db(monkeypatch)
    response = login("user").get(path)
    assert response.status_code == 403
    assert response.json()["detail"] == "Insufficient role"


@pytest.mark.parametrize("path", ADMIN_READS)
def test_clinician_cannot_read_admin_console(login, monkeypatch, path):
    _forbid_db(monkeypatch)
    assert login("clinician").get(path).status_code == 403


@pytest.mark.parametrize(("path", "body"), ADMIN_WRITES)
def test_plain_user_cannot_write_admin_console(login, monkeypatch, path, body):
    _forbid_db(monkeypatch)
    assert login("user").post(path, json=body).status_code == 403


@pytest.mark.parametrize(("path", "body"), ADMIN_WRITES)
def test_clinician_cannot_write_admin_console(login, monkeypatch, path, body):
    _forbid_db(monkeypatch)
    assert login("clinician").post(path, json=body).status_code == 403


def test_admin_email_bootstrap_grants_admin(login, monkeypatch):
    monkeypatch.setattr("main.ADMIN_EMAILS", ["Ops@Example.com"])
    monkeypatch.setattr("main.CLINICIAN_EMAILS", [])
    monkeypatch.setattr("main._profile_role", lambda _user: "user")
    monkeypatch.setattr("main.admin_rows", lambda *a, **k: [])
    client = login("user", email="ops@example.com")
    assert client.get("/api/v1/admin/safety-events").status_code == 200


def test_admin_can_list_safety_events(login, monkeypatch):
    monkeypatch.setattr(
        "main.admin_safety_events_rows", lambda *a, **k: [{"id": "evt-1"}]
    )
    response = login("admin").get("/api/v1/admin/safety-events")
    assert response.status_code == 200
    assert response.json()["events"] == [{"id": "evt-1"}]


def test_admin_can_read_observability(login, monkeypatch):
    monkeypatch.setattr("main._audit", lambda *a, **k: None)
    response = login("admin").get("/api/v1/admin/observability")
    assert response.status_code == 200
    assert "metrics" in response.json()
    assert "spend" in response.json()


def _record_scoped_reads(monkeypatch) -> list[dict]:
    calls: list[dict] = []

    def fake(table, *, columns, limit, since=None, order_by="created_at"):
        calls.append({"table": table, "columns": columns, "since": since})
        return []

    monkeypatch.setattr("main.admin_scoped_rows", fake)
    return calls


def test_model_quality_reads_are_windowed_and_projected(login, monkeypatch):
    calls = _record_scoped_reads(monkeypatch)

    response = login("admin").get("/api/v1/admin/model-quality")

    assert response.status_code == 200
    assert response.json()["windowDays"] == MODEL_HEALTH_WINDOW_DAYS
    assert {call["table"] for call in calls} == {"chat_history", "feedback"}
    assert all(call["since"] for call in calls)
    assert all("*" not in call["columns"] for call in calls)


def test_analytics_reads_project_only_needed_columns(login, monkeypatch):
    calls = _record_scoped_reads(monkeypatch)

    response = login("admin").get("/api/v1/admin/analytics")

    assert response.status_code == 200
    assert {call["table"] for call in calls} == {
        "profiles",
        "chat_history",
        "gratitude_journal",
        "safety_events",
        "nps_responses",
    }
    assert all(call["columns"] and "*" not in call["columns"] for call in calls)


# ---------------------------------------------------------------------------
# Clinician report authorisation and share lifecycle
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("path", ["/api/v1/clinician/report/abc123"])
def test_plain_user_cannot_read_clinician_report(login, monkeypatch, path):
    _forbid_db(monkeypatch)
    assert login("user").get(path).status_code == 403


def test_clinician_with_live_share_gets_scoped_report(login, monkeypatch):
    queried: list[tuple[str, str, str]] = []

    def fake_subject_rows(table, subject_id, *, limit=200, columns="created_at", **_):
        queried.append((table, subject_id, columns))
        return {
            "assessments": [
                {"instrument": "phq-9", "score": 12, "severity": "moderate",
                 "flagged": False, "created_at": "2026-02-01T00:00:00+00:00"},
            ],
            "gratitude_journal": [{"mood_score": 7, "created_at": "2026-02-02T00:00:00+00:00"}],
            "chat_history": [{"created_at": "2026-02-03T00:00:00+00:00"}],
        }[table]

    monkeypatch.setattr("main.get_clinician_share", lambda _code: _share())
    monkeypatch.setattr("main.subject_rows", fake_subject_rows)
    monkeypatch.setattr("main.record_report", lambda *a, **k: None)

    response = login("clinician").get("/api/v1/clinician/report/code-abc")
    assert response.status_code == 200

    report = response.json()["report"]
    assert report["subject"] == SUBJECT_ID
    assert report["summary"]["sessions"] == 1
    assert report["assessments"][0]["severity"] == "moderate"
    assert report["scopes"] == ["assessments", "mood", "summary"]

    # Every read is filtered to the subject by the database, never in Python.
    assert {table for table, _, _ in queried} == {
        "assessments",
        "gratitude_journal",
        "chat_history",
    }
    assert all(subject == SUBJECT_ID for _, subject, _ in queried)


def test_report_only_queries_the_granted_scopes(login, monkeypatch):
    queried: list[str] = []

    def fake_subject_rows(table, _subject_id, **_):
        queried.append(table)
        return []

    monkeypatch.setattr(
        "main.get_clinician_share", lambda _code: _share(scopes=["summary"])
    )
    monkeypatch.setattr("main.subject_rows", fake_subject_rows)
    monkeypatch.setattr("main.record_report", lambda *a, **k: None)

    response = login("clinician").get("/api/v1/clinician/report/code-abc")
    assert response.status_code == 200
    assert "assessments" not in queried
    assert "assessments" not in response.json()["report"]
    assert "mood" not in response.json()["report"]


def test_revoked_share_is_rejected(login, monkeypatch):
    monkeypatch.setattr(
        "main.get_clinician_share", lambda _code: _share(status="revoked")
    )
    monkeypatch.setattr(
        "main.subject_rows",
        lambda *_a, **_k: pytest.fail("report rows must not be read for a revoked share"),
    )
    response = login("clinician").get("/api/v1/clinician/report/code-abc")
    assert response.status_code == 404
    assert response.json()["detail"] == "Share not found or revoked"


def test_missing_share_is_rejected(login, monkeypatch):
    monkeypatch.setattr("main.get_clinician_share", lambda _code: None)
    assert login("admin").get("/api/v1/clinician/report/nope").status_code == 404


@pytest.mark.parametrize(
    "expires_at",
    [
        (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
        (datetime.now(UTC) - timedelta(days=30)).isoformat().replace("+00:00", "Z"),
        # Naive timestamps are treated as UTC rather than crashing.
        (datetime.now(UTC) - timedelta(days=1)).replace(tzinfo=None).isoformat(),
    ],
)
def test_expired_share_is_rejected(login, monkeypatch, expires_at):
    monkeypatch.setattr(
        "main.get_clinician_share", lambda _code: _share(expires_at=expires_at)
    )
    monkeypatch.setattr(
        "main.subject_rows",
        lambda *_a, **_k: pytest.fail("report rows must not be read for an expired share"),
    )
    response = login("clinician").get("/api/v1/clinician/report/code-abc")
    assert response.status_code == 410
    assert response.json()["detail"] == "Share has expired"


def test_admin_can_read_report(login, monkeypatch):
    monkeypatch.setattr("main.get_clinician_share", lambda _code: _share())
    monkeypatch.setattr("main.subject_rows", lambda *_a, **_k: [])
    monkeypatch.setattr("main.record_report", lambda *a, **k: None)
    assert login("admin").get("/api/v1/clinician/report/code-abc").status_code == 200


def test_clinician_cannot_open_a_share_addressed_to_someone_else(login, monkeypatch):
    monkeypatch.setattr(
        "main.get_clinician_share",
        lambda _code: _share(clinician_email="other.clinician@example.com"),
    )
    monkeypatch.setattr(
        "main.subject_rows",
        lambda *_a, **_k: pytest.fail("report rows must not be read for another clinician"),
    )

    response = login("clinician", email="clinician@example.com").get(
        "/api/v1/clinician/report/code-abc"
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Share is not addressed to this clinician"


def test_clinician_with_unknown_email_is_denied(login, monkeypatch):
    monkeypatch.setattr("main.get_clinician_share", lambda _code: _share())
    monkeypatch.setattr(
        "main.subject_rows",
        lambda *_a, **_k: pytest.fail("report rows must not be read without an email"),
    )

    # _email_for returning None must fail closed rather than skip the binding.
    response = login("clinician", email=None).get("/api/v1/clinician/report/code-abc")
    assert response.status_code == 403


def test_admin_can_open_a_share_addressed_to_another_clinician(login, monkeypatch):
    monkeypatch.setattr(
        "main.get_clinician_share",
        lambda _code: _share(clinician_email="other.clinician@example.com"),
    )
    monkeypatch.setattr("main.subject_rows", lambda *_a, **_k: [])
    monkeypatch.setattr("main.record_report", lambda *a, **k: None)

    response = login("admin", email="ops@example.com").get(
        "/api/v1/clinician/report/code-abc"
    )
    assert response.status_code == 200


def test_share_without_trustworthy_expiry_is_expired():
    # Malformed or missing expiries must fail closed, never grant access.
    assert _share_expired(None) is True
    assert _share_expired("") is True
    assert _share_expired("not-a-date") is True
    assert _share_expired("2026-02-30T00:00:00+00:00") is True
    assert _share_expired((datetime.now(UTC) + timedelta(days=1)).isoformat()) is False


def test_malformed_expiry_is_rejected_by_the_endpoint(login, monkeypatch):
    monkeypatch.setattr(
        "main.get_clinician_share", lambda _code: _share(expires_at="not-a-date")
    )
    monkeypatch.setattr(
        "main.subject_rows",
        lambda *_a, **_k: pytest.fail("report rows must not be read with a bad expiry"),
    )
    response = login("clinician").get("/api/v1/clinician/report/code-abc")
    assert response.status_code == 410


# ---------------------------------------------------------------------------
# Server-side subject filtering
# ---------------------------------------------------------------------------
class _FakeQuery:
    def __init__(self, table: str, data: list[dict]):
        self.table_name = table
        self._data = data
        self.columns = "*"
        self.filters: list[tuple[str, str]] = []
        self.lower_bounds: list[tuple[str, str]] = []
        self.is_filters: list[tuple[str, object, bool]] = []
        self.negate_next = False
        self.order_by: tuple[str, bool] | None = None
        self.limit_value: int | None = None

    def select(self, columns):
        self.columns = columns
        return self

    def eq(self, column, value):
        self.filters.append((column, value))
        return self

    def gte(self, column, value):
        self.lower_bounds.append((column, value))
        return self

    def is_(self, column, value):
        self.is_filters.append((column, value, self.negate_next))
        self.negate_next = False
        return self

    @property
    def not_(self):
        self.negate_next = True
        return self

    def order(self, column, desc=False):
        self.order_by = (column, desc)
        return self

    def limit(self, value):
        self.limit_value = value
        return self

    def execute(self):
        return SimpleNamespace(data=self._data)


def test_subject_rows_filters_in_the_query(monkeypatch):
    queries: list[_FakeQuery] = []

    def table(name):
        query = _FakeQuery(name, [{"created_at": "2026-02-01T00:00:00+00:00"}])
        queries.append(query)
        return query

    monkeypatch.setattr(
        "core.database.get_admin_client", lambda: SimpleNamespace(table=table)
    )

    rows = database.subject_rows(
        "assessments", SUBJECT_ID, limit=5, columns="instrument, score"
    )

    assert rows == [{"created_at": "2026-02-01T00:00:00+00:00"}]
    assert queries[0].table_name == "assessments"
    assert queries[0].filters == [("user_id", SUBJECT_ID)]
    assert queries[0].columns == "instrument, score"
    assert queries[0].limit_value == 5
    assert queries[0].order_by == ("created_at", True)


def test_subject_rows_requires_a_subject(monkeypatch):
    monkeypatch.setattr(
        "core.database.get_admin_client",
        lambda: pytest.fail("no query should run without a subject id"),
    )
    assert database.subject_rows("assessments", "", columns="created_at") == []


def test_subject_rows_survives_backend_failure(monkeypatch):
    def boom():
        raise RuntimeError("supabase down")

    monkeypatch.setattr("core.database.get_admin_client", boom)
    assert database.subject_rows("assessments", SUBJECT_ID, columns="created_at") == []


def test_admin_scoped_rows_bounds_and_projects_in_the_query(monkeypatch):
    queries: list[_FakeQuery] = []

    def table(name):
        query = _FakeQuery(name, [{"severity": "high"}])
        queries.append(query)
        return query

    monkeypatch.setattr(
        "core.database.get_admin_client", lambda: SimpleNamespace(table=table)
    )

    rows = database.admin_scoped_rows(
        "safety_events",
        columns="severity, reviewed_at",
        limit=500,
        since="2026-11-01T00:00:00+00:00",
    )

    assert rows == [{"severity": "high"}]
    query = queries[0]
    assert query.table_name == "safety_events"
    assert query.columns == "severity, reviewed_at"
    assert query.limit_value == 500
    assert query.lower_bounds == [("created_at", "2026-11-01T00:00:00+00:00")]
    assert query.order_by == ("created_at", True)


def test_admin_scoped_rows_without_a_window_has_no_lower_bound(monkeypatch):
    queries: list[_FakeQuery] = []

    def table(name):
        query = _FakeQuery(name, [])
        queries.append(query)
        return query

    monkeypatch.setattr(
        "core.database.get_admin_client", lambda: SimpleNamespace(table=table)
    )

    database.admin_scoped_rows("profiles", columns="id, created_at", limit=5000)
    assert queries[0].lower_bounds == []


def test_admin_scoped_rows_survives_backend_failure(monkeypatch):
    def boom():
        raise RuntimeError("supabase down")

    monkeypatch.setattr("core.database.get_admin_client", boom)
    assert database.admin_scoped_rows("profiles", columns="id", limit=1) == []


@pytest.mark.parametrize(
    ("status", "expected_filter"),
    [
        ("open", ("reviewed_at", None, False)),
        ("reviewed", ("reviewed_at", None, True)),
        ("all", None),
    ],
)
def test_safety_event_queue_filters_in_the_query(
    monkeypatch, status, expected_filter
):
    queries: list[_FakeQuery] = []

    def table(name):
        query = _FakeQuery(name, [{"id": "evt-1"}])
        queries.append(query)
        return query

    monkeypatch.setattr(
        "core.database.get_admin_client", lambda: SimpleNamespace(table=table)
    )

    rows = database.admin_safety_events_rows(status, limit=25)

    assert rows == [{"id": "evt-1"}]
    query = queries[0]
    assert query.order_by == ("created_at", True)
    assert query.limit_value == 25
    assert "*" not in query.columns
    assert "message_excerpt" in query.columns
    if expected_filter is None:
        assert query.is_filters == []
    else:
        assert query.is_filters == [expected_filter]


# ---------------------------------------------------------------------------
# Share-code hashing: only a digest is persisted
# ---------------------------------------------------------------------------
def test_share_codes_are_hashed_at_rest_and_returned_once(monkeypatch):
    inserted: list[dict] = []

    class _Insert:
        def insert(self, values):
            inserted.append(values)
            return self

        def execute(self):
            return SimpleNamespace(data=[{**inserted[-1], "id": "share-1"}])

    monkeypatch.setattr(
        "core.database._client_for",
        lambda _token: SimpleNamespace(table=lambda _n: _Insert()),
    )

    created = database.create_clinician_share(
        SUBJECT_ID, "clinician@example.com", ["summary"], access_token="token"
    )

    assert created and created["code"]
    assert "code_hash" in inserted[0]
    assert "code" not in inserted[0]
    assert inserted[0]["code_hash"] == database._share_code_hash(created["code"])


def test_share_lookup_uses_the_digest_not_the_raw_code(monkeypatch):
    looked_up: list[tuple[str, object]] = []

    class _Lookup:
        def select(self, _columns):
            return self

        def eq(self, column, value):
            looked_up.append((column, value))
            return self

        def limit(self, _value):
            return self

        def execute(self):
            return SimpleNamespace(data=[])

    monkeypatch.setattr(
        "core.database.get_admin_client", lambda: SimpleNamespace(table=lambda _n: _Lookup())
    )

    assert database.get_clinician_share("  raw-code  ") is None
    assert looked_up == [("code_hash", database._share_code_hash("raw-code"))]
