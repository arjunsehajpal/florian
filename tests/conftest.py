from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from florian.config import Settings
from florian.main import create_app


@pytest.fixture
def app(tmp_path: Path):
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
    return create_app(settings)


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c
