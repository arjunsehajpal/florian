from __future__ import annotations

import sqlite3
import subprocess

import pytest

from florian.config import Settings
from florian.db.repository import SQLiteRepository
from florian.executors.supervisor.loop import ExecutorSupervisor
from florian.gitops.integrator import GitIntegrator
from florian.policies.engine import PolicyEngine
from florian.sandbox.docker_runner import DockerRunner
from florian.sandbox.policy import SandboxPolicy
from florian.sandbox.worktree import WorktreeManager
from florian.services.task_service import TaskService
from florian.workflow.graph import PhaseEngine


def _service(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=repo_root, check=True, capture_output=True, text=True)
    subprocess.run(["git", "config", "user.email", "florian@example.com"], cwd=repo_root, check=True, capture_output=True, text=True)
    subprocess.run(["git", "config", "user.name", "Florian Bot"], cwd=repo_root, check=True, capture_output=True, text=True)
    (repo_root / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=repo_root, check=True, capture_output=True, text=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=repo_root, check=True, capture_output=True, text=True)

    runtime_dir = tmp_path / ".florian"
    settings = Settings(
        repo_root=repo_root,
        runtime_dir=runtime_dir,
        db_path=runtime_dir / "tasks" / "florian.db",
        default_executor="codex",
        target_branch="main",
        max_retries=2,
        run_timeout_seconds=120,
        sandbox_network="none",
        sandbox_mode="local",
        sandbox_docker_image="python:3.12-alpine",
        verification_require_lint=False,
        verification_compile_command="true",
        verification_test_command="true",
        verification_lint_command="true",
        executor_allowlist=("codex", "claude", "amp"),
    )
    settings.ensure_runtime_dirs()
    repo = SQLiteRepository(settings.db_path, settings.runtime_dir)
    service = TaskService(
        repo=repo,
        phase_engine=PhaseEngine(),
        supervisor=ExecutorSupervisor(),
        worktree_manager=WorktreeManager(repo_root=settings.repo_root, runtime_dir=settings.runtime_dir),
        sandbox_policy=SandboxPolicy(),
        docker_runner=DockerRunner(image=settings.sandbox_docker_image, network=settings.sandbox_network),
        git_integrator=GitIntegrator(repo_root=settings.repo_root, runtime_dir=settings.runtime_dir),
        policy_engine=PolicyEngine(require_lint=settings.verification_require_lint),
        sandbox_mode=settings.sandbox_mode,
        verification_compile_command=settings.verification_compile_command,
        verification_test_command=settings.verification_test_command,
        verification_lint_command=settings.verification_lint_command,
        max_retries=2,
        run_timeout_seconds=settings.run_timeout_seconds,
    )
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
