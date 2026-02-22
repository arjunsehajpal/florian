from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from florian.config import Settings
from florian.executors.adapters.factory import ExecutorFactory


@dataclass(frozen=True)
class ExecutorDiagnostic:
    name: str
    installed: bool
    path: str | None
    version: str | None
    supported: bool
    auth_ready: str
    capabilities: dict[str, Any]
    issues: list[str]


def _version_for(binary: str) -> str | None:
    try:
        proc = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=2, check=False)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    text = (proc.stdout or proc.stderr or "").strip()
    if not text:
        return None
    return text.splitlines()[0][:200]


def _auth_readiness(executor_name: str) -> tuple[str, list[str]]:
    # best-effort readiness: env var tokens where commonly applicable.
    issues: list[str] = []
    if executor_name == "codex":
        if os.getenv("OPENAI_API_KEY"):
            return "true", issues
        return "unknown", ["OPENAI_API_KEY not set (may still work if codex CLI uses local auth session)"]
    if executor_name == "claude":
        if os.getenv("ANTHROPIC_API_KEY"):
            return "true", issues
        return "unknown", ["ANTHROPIC_API_KEY not set (may still work if claude CLI uses local auth session)"]
    return "unknown", issues


def inspect_executors(factory: ExecutorFactory | None = None) -> list[dict[str, Any]]:
    f = factory or ExecutorFactory()
    out: list[dict[str, Any]] = []
    for name in f.list_supported():
        adapter = f.create(name)
        binary = name
        path = shutil.which(binary)
        installed = path is not None
        version = _version_for(binary) if installed else None
        auth_ready, auth_issues = _auth_readiness(name)
        issues: list[str] = []
        if not installed:
            issues.append(f"{binary} not found in PATH")
        if installed and version is None:
            issues.append(f"could not determine version for {binary}")
        issues.extend(auth_issues)

        diag = ExecutorDiagnostic(
            name=name,
            installed=installed,
            path=path,
            version=version,
            supported=True,
            auth_ready=auth_ready,
            capabilities=asdict(adapter.capabilities),
            issues=issues,
        )
        out.append(asdict(diag))
    return out


def config_report(settings: Settings) -> dict[str, Any]:
    report = {
        "repo_root": str(settings.repo_root),
        "runtime_dir": str(settings.runtime_dir),
        "db_path": str(settings.db_path),
        "default_executor": settings.default_executor,
        "target_branch": settings.target_branch,
        "max_retries": settings.max_retries,
        "run_timeout_seconds": settings.run_timeout_seconds,
        "sandbox_network": settings.sandbox_network,
        "sandbox_mode": settings.sandbox_mode,
        "sandbox_docker_image": settings.sandbox_docker_image,
        "verification_require_lint": settings.verification_require_lint,
        "verification_compile_command": settings.verification_compile_command,
        "verification_test_command": settings.verification_test_command,
        "verification_lint_command": settings.verification_lint_command,
        "executor_allowlist": list(settings.executor_allowlist),
    }
    return report


def doctor_report(settings: Settings, factory: ExecutorFactory | None = None) -> dict[str, Any]:
    runtime_dir = settings.runtime_dir
    db_parent = settings.db_path.parent

    runtime_ok = runtime_dir.exists() and runtime_dir.is_dir()
    db_parent_ok = db_parent.exists() and db_parent.is_dir()
    repo_ok = settings.repo_root.exists() and (settings.repo_root / ".git").exists()

    executors = inspect_executors(factory)
    blocking_issues: list[str] = []
    for ex in executors:
        if not ex["installed"]:
            blocking_issues.append(f"executor_missing:{ex['name']}")

    if not repo_ok:
        blocking_issues.append("repo_root_not_git_repo")
    if not runtime_ok:
        blocking_issues.append("runtime_dir_missing")
    if not db_parent_ok:
        blocking_issues.append("db_parent_missing")

    return {
        "ok": len(blocking_issues) == 0,
        "runtime": {
            "repo_root": str(settings.repo_root),
            "repo_is_git": repo_ok,
            "runtime_dir": str(runtime_dir),
            "runtime_dir_exists": runtime_ok,
            "db_path": str(settings.db_path),
            "db_parent_exists": db_parent_ok,
        },
        "executors": executors,
        "blocking_issues": blocking_issues,
    }


def dumps_pretty(data: dict[str, Any]) -> str:
    return json.dumps(data, indent=2, sort_keys=True)
