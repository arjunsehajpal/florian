from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class WorktreeInfo:
    task_id: str
    short_id: str
    branch: str
    path: Path


class WorktreeManager:
    def __init__(self, repo_root: Path, runtime_dir: Path) -> None:
        self.repo_root = repo_root
        self.runtime_dir = runtime_dir
        self.worktrees_root = runtime_dir / "worktrees"

    @staticmethod
    def branch_name(short_id: str) -> str:
        return f"feature/task-{short_id}"

    def ensure_repo(self) -> None:
        result = subprocess.run(
            ["git", "-C", str(self.repo_root), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0 or result.stdout.strip() != "true":
            raise RuntimeError(f"repo_root is not a git repository: {self.repo_root}")

    def ensure_task_worktree(self, task_id: str, short_id: str, target_branch: str) -> WorktreeInfo:
        self.ensure_repo()
        branch = self.branch_name(short_id)
        path = self.worktrees_root / task_id
        path.parent.mkdir(parents=True, exist_ok=True)

        # Create branch from target if missing.
        branch_check = subprocess.run(
            ["git", "-C", str(self.repo_root), "show-ref", "--verify", f"refs/heads/{branch}"],
            capture_output=True,
            text=True,
            check=False,
        )
        if branch_check.returncode != 0:
            subprocess.run(
                ["git", "-C", str(self.repo_root), "branch", branch, target_branch],
                check=True,
                capture_output=True,
                text=True,
            )

        # If worktree already exists, keep it.
        if (path / ".git").exists() or path.exists() and any(path.iterdir()):
            return WorktreeInfo(task_id=task_id, short_id=short_id, branch=branch, path=path)

        subprocess.run(
            ["git", "-C", str(self.repo_root), "worktree", "add", "--force", str(path), branch],
            check=True,
            capture_output=True,
            text=True,
        )
        return WorktreeInfo(task_id=task_id, short_id=short_id, branch=branch, path=path)

    def remove_worktree(self, path: Path) -> None:
        subprocess.run(
            ["git", "-C", str(self.repo_root), "worktree", "remove", "--force", str(path)],
            check=False,
            capture_output=True,
            text=True,
        )
