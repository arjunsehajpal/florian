from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from florian.config import Settings
from florian.main import create_app


@pytest.fixture
def app(tmp_path: Path):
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
    return create_app(settings)


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c
