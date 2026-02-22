from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    repo_root: Path
    runtime_dir: Path
    db_path: Path
    default_executor: str
    target_branch: str
    max_retries: int
    run_timeout_seconds: int
    sandbox_network: str
    sandbox_mode: str
    sandbox_docker_image: str
    verification_require_lint: bool
    verification_compile_command: str
    verification_test_command: str
    verification_lint_command: str
    executor_allowlist: tuple[str, ...]

    @staticmethod
    def from_env() -> "Settings":
        runtime_dir = Path(os.getenv("FLORIAN_RUNTIME_DIR", ".florian"))
        db_path = Path(os.getenv("FLORIAN_DB_PATH", str(runtime_dir / "tasks" / "florian.db")))
        allowlist = tuple(
            item.strip() for item in os.getenv("FLORIAN_EXECUTOR_ALLOWLIST", "codex,claude,amp").split(",") if item.strip()
        )
        return Settings(
            repo_root=Path(os.getenv("FLORIAN_REPO_ROOT", str(Path.cwd()))),
            runtime_dir=runtime_dir,
            db_path=db_path,
            default_executor=os.getenv("FLORIAN_DEFAULT_EXECUTOR", "codex"),
            target_branch=os.getenv("FLORIAN_TARGET_BRANCH", "main"),
            max_retries=int(os.getenv("FLORIAN_MAX_RETRIES", "3")),
            run_timeout_seconds=int(os.getenv("FLORIAN_RUN_TIMEOUT_SECONDS", "1800")),
            sandbox_network=os.getenv("FLORIAN_SANDBOX_NETWORK", "none"),
            sandbox_mode=os.getenv("FLORIAN_SANDBOX_MODE", "local"),
            sandbox_docker_image=os.getenv("FLORIAN_SANDBOX_DOCKER_IMAGE", "python:3.12-alpine"),
            verification_require_lint=os.getenv("FLORIAN_VERIFICATION_REQUIRE_LINT", "false").lower() == "true",
            verification_compile_command=os.getenv("FLORIAN_VERIFICATION_COMPILE_COMMAND", "true"),
            verification_test_command=os.getenv("FLORIAN_VERIFICATION_TEST_COMMAND", "true"),
            verification_lint_command=os.getenv("FLORIAN_VERIFICATION_LINT_COMMAND", "true"),
            executor_allowlist=allowlist,
        )

    def ensure_runtime_dirs(self) -> None:
        for rel in ("tasks", "logs", "worktrees", "artifacts"):
            (self.runtime_dir / rel).mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
