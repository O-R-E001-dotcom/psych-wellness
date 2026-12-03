from __future__ import annotations

import re
from pathlib import Path


def test_every_user_table_has_rls(project_root: Path):
    sql = (project_root / "supabase" / "migrations" / "0001_init.sql").read_text(
        encoding="utf-8"
    )
    for table in [
        "profiles",
        "chat_history",
        "gratitude_journal",
        "consents",
        "safety_events",
        "feedback",
        "audit_logs",
        "crisis_resources",
    ]:
        assert re.search(
            rf"alter table public\.{table}\s+enable row level security;",
            sql,
            re.IGNORECASE,
        ), f"{table} is missing RLS"


def test_user_tables_are_scoped_to_auth_uid(project_root: Path):
    sql = (project_root / "supabase" / "migrations" / "0001_init.sql").read_text(
        encoding="utf-8"
    )
    assert "auth.uid()" in sql
    assert sql.count("user_id = auth.uid()") >= 6


def test_audit_logs_has_no_user_policy(project_root: Path):
    sql = (project_root / "supabase" / "migrations" / "0001_init.sql").read_text(
        encoding="utf-8"
    )
    audit_section = sql.split("-- Audit log", 1)[1].split(
        "-- Content-managed crisis resources", 1
    )[0]
    assert "create policy" not in audit_section.lower()
