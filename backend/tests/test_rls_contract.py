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


def test_new_user_tables_have_rls(project_root: Path):
    sql = (project_root / "supabase" / "migrations" / "0002_credibility.sql").read_text(
        encoding="utf-8"
    )
    for table in [
        "user_preferences",
        "memory_summaries",
        "assessments",
        "care_plans",
        "module_progress",
        "clinician_links",
        "referrals",
        "reports",
        "analytics_events",
        "nps_responses",
    ]:
        assert re.search(
            rf"alter table public\.{table}\s+enable row level security;",
            sql,
            re.IGNORECASE,
        ), f"{table} is missing RLS"


def test_clinician_links_cannot_be_read_by_other_users(project_root: Path):
    sql = (project_root / "supabase" / "migrations" / "0002_credibility.sql").read_text(
        encoding="utf-8"
    )
    policies = re.findall(
        r'(create policy "[^"]+" on public\.clinician_links.*?;)',
        sql,
        re.DOTALL | re.IGNORECASE,
    )
    assert policies, "no clinician_links policies found"
    select_policies = [
        policy
        for policy in policies
        if "for select" in policy.lower()
    ]
    assert select_policies
    assert all("user_id = auth.uid()" in policy for policy in select_policies)


def test_reports_have_no_user_policy(project_root: Path):
    sql = (project_root / "supabase" / "migrations" / "0002_credibility.sql").read_text(
        encoding="utf-8"
    )
    assert not re.search(
        r'create policy "[^"]+" on public\.reports', sql, re.IGNORECASE
    )

