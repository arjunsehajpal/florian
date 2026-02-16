from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    runtime_dir: Path
    db_path: Path
    default_executor: str
    target_branch: str
    max_retries: int
    run_timeout_seconds: int
    sandbox_network: str
    executor_allowlist: tuple[str, ...]

    @staticmethod
    def from_env() -> "Settings":
        runtime_dir = Path(os.getenv("FLORIAN_RUNTIME_DIR", ".florian"))
        db_path = Path(os.getenv("FLORIAN_DB_PATH", str(runtime_dir / "tasks" / "florian.db")))
        allowlist = tuple(
            item.strip() for item in os.getenv("FLORIAN_EXECUTOR_ALLOWLIST", "codex,claude,amp").split(",") if item.strip()
        )
        return Settings(
            runtime_dir=runtime_dir,
            db_path=db_path,
            default_executor=os.getenv("FLORIAN_DEFAULT_EXECUTOR", "codex"),
            target_branch=os.getenv("FLORIAN_TARGET_BRANCH", "main"),
            max_retries=int(os.getenv("FLORIAN_MAX_RETRIES", "3")),
            run_timeout_seconds=int(os.getenv("FLORIAN_RUN_TIMEOUT_SECONDS", "1800")),
            sandbox_network=os.getenv("FLORIAN_SANDBOX_NETWORK", "none"),
            executor_allowlist=allowlist,
        )

    def ensure_runtime_dirs(self) -> None:
        for rel in ("tasks", "logs", "worktrees", "artifacts"):
            (self.runtime_dir / rel).mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
