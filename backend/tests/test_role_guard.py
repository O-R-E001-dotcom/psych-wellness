"""Regression contract for the profile-role privilege-escalation guard.

These checks read the migration that is actually shipped. If the trigger is
removed or weakened, CI fails. Live RLS behaviour is verified with the manual
steps in ``docs/rls-checks.sql`` against a real Supabase project.
"""

from __future__ import annotations

import re
from pathlib import Path


def _sql(project_root: Path, name: str) -> str:
    return (project_root / "supabase" / "migrations" / name).read_text(
        encoding="utf-8"
    )


def test_guard_trigger_covers_insert_and_update(project_root: Path):
    sql = _sql(project_root, "0003_role_guard.sql").lower()
    assert re.search(
        r"create trigger profiles_role_guard\s+before insert or update\s+"
        r"on public\.profiles\s+for each row execute function\s+"
        r"public\.enforce_profile_role_assignment\(\)",
        sql,
    )


def test_guard_denies_only_caller_controlled_roles(project_root: Path):
    sql = _sql(project_root, "0003_role_guard.sql").lower()
    assert "current_user in ('authenticated', 'anon')" in sql
    # service_role and postgres must remain able to assign roles.
    assert "current_user in ('service_role'" not in sql
    assert "current_user in ('postgres'" not in sql


def test_guard_blocks_role_self_assignment_on_insert(project_root: Path):
    sql = _sql(project_root, "0003_role_guard.sql").lower()
    assert "tg_op = 'insert'" in sql
    assert re.search(
        r"coalesce\(new\.role, 'user'\) <> 'user'\s+then\s+raise exception",
        sql,
    )


def test_guard_blocks_role_change_on_update(project_root: Path):
    sql = _sql(project_root, "0003_role_guard.sql").lower()
    assert "new.role is distinct from old.role" in sql
    assert "raise exception 'role cannot be changed by the caller'" in sql


def test_profile_update_privilege_is_restored(project_root: Path):
    # 0003's column-level grant broke ordinary profile edits; 0005 restores
    # table-level UPDATE. The role guard must still be the security boundary.
    guard = _sql(project_root, "0003_role_guard.sql").lower()
    fix = _sql(project_root, "0005_profile_update_grant.sql").lower()
    assert "grant update on public.profiles to authenticated" in fix
    assert "create trigger profiles_role_guard" in guard
    assert "new.role is distinct from old.role" in guard


def test_guard_is_applied_to_the_role_column_introduced_by_0002(project_root: Path):
    """The guard is only meaningful because 0002 adds a user-visible role."""

    earlier = _sql(project_root, "0002_credibility.sql").lower()
    guard = _sql(project_root, "0003_role_guard.sql").lower()
    assert "add column if not exists role text not null default 'user'" in earlier
    assert "on public.profiles" in guard
