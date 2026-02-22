from __future__ import annotations

from florian.config import Settings


def test_runtime_endpoints(client):
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    executors = client.get("/api/v1/executors")
    assert executors.status_code == 200
    assert isinstance(executors.json(), list)
    names = {item["name"] for item in executors.json()}
    assert {"codex", "claude", "amp"}.issubset(names)

    doctor = client.get("/api/v1/doctor")
    assert doctor.status_code == 200
    data = doctor.json()
    assert "runtime" in data
    assert "executors" in data
    assert "blocking_issues" in data

    config = client.get("/api/v1/config")
    assert config.status_code == 200
    cfg = config.json()
    assert "repo_root" in cfg
    assert "runtime_dir" in cfg
    assert "verification_test_command" in cfg


def test_settings_from_env_loading(monkeypatch):
    monkeypatch.setenv("FLORIAN_REPO_ROOT", "/tmp/repo-x")
    monkeypatch.setenv("FLORIAN_RUNTIME_DIR", "/tmp/runtime-x")
    monkeypatch.setenv("FLORIAN_DB_PATH", "/tmp/runtime-x/tasks/db.sqlite")
    monkeypatch.setenv("FLORIAN_DEFAULT_EXECUTOR", "claude")
    monkeypatch.setenv("FLORIAN_VERIFICATION_REQUIRE_LINT", "true")
    monkeypatch.setenv("FLORIAN_VERIFICATION_COMPILE_COMMAND", "python -m py_compile app.py")

    settings = Settings.from_env()

    assert str(settings.repo_root) == "/tmp/repo-x"
    assert str(settings.runtime_dir) == "/tmp/runtime-x"
    assert str(settings.db_path) == "/tmp/runtime-x/tasks/db.sqlite"
    assert settings.default_executor == "claude"
    assert settings.verification_require_lint is True
    assert settings.verification_compile_command == "python -m py_compile app.py"
