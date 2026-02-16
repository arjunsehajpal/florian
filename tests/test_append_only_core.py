from __future__ import annotations

import sqlite3

import pytest

from florian.config import Settings
from florian.db.repository import SQLiteRepository
from florian.services.task_service import TaskService
from florian.workflow.graph import PhaseEngine


def _service(tmp_path):
    runtime_dir = tmp_path / ".florian"
    settings = Settings(
        runtime_dir=runtime_dir,
        db_path=runtime_dir / "tasks" / "florian.db",
        default_executor="codex",
        target_branch="main",
        max_retries=2,
        run_timeout_seconds=120,
        sandbox_network="none",
        executor_allowlist=("codex", "claude", "amp"),
    )
    settings.ensure_runtime_dirs()
    repo = SQLiteRepository(settings.db_path, settings.runtime_dir)
    service = TaskService(repo=repo, phase_engine=PhaseEngine(), max_retries=2)
    service.init_db()
    return service, settings


def test_plan_versions_are_append_only_and_retry_reset(tmp_path):
    svc, settings = _service(tmp_path)
    task = svc.create_task("Build feature", "SERENDIPITY", "codex", None, "main")

    task = svc.transition(task.id, "start_plan")
    task = svc.complete_plan(task.id, "# Plan v1")
    assert task.phase == "Task"

    # Simulate retry increments and then plan edit reset.
    task = svc.create_spec(task.id, "# Spec", created_by_executor="codex")
    task = svc.mark_implementation_done(task.id)
    task = svc.mark_checks_failed(task.id)
    assert task.retry_count_current_phase == 1

    task = svc.mark_implementation_done(task.id)
    task = svc.transition(task.id, "needs_spec_change")
    svc.complete_plan(task.id, "# Plan v2")
    task = svc.get_task(task.id)
    assert task.retry_count_current_phase == 0
    assert task.retry_count_total == 1

    p1 = settings.runtime_dir / "artifacts" / task.id / "plan" / "v1.md"
    p2 = settings.runtime_dir / "artifacts" / task.id / "plan" / "v2.md"
    assert p1.exists()
    assert p2.exists()
    assert p1.read_text() == "# Plan v1"
    assert p2.read_text() == "# Plan v2"


def test_append_only_trigger_blocks_updates(tmp_path):
    svc, settings = _service(tmp_path)
    task = svc.create_task("Build feature", "SERENDIPITY", "codex", None, "main")
    svc.transition(task.id, "start_plan")
    svc.complete_plan(task.id, "# Plan v1")

    conn = sqlite3.connect(settings.db_path)
    with conn:
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute("UPDATE task_plans SET version = 99")
