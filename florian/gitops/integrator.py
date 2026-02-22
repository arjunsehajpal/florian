from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class IntegrationResult:
    task_branch: str
    target_branch: str
    squash_commit_sha: str
    message: str


class GitIntegrator:
    def __init__(self, repo_root: Path, runtime_dir: Path) -> None:
        self.repo_root = repo_root
        self.runtime_dir = runtime_dir

    def _run(self, args: list[str], cwd: Path | None = None) -> str:
        result = subprocess.run(args, cwd=str(cwd) if cwd else None, capture_output=True, text=True, check=True)
        return result.stdout.strip()

    def _run_no_raise(self, args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(args, cwd=str(cwd) if cwd else None, capture_output=True, text=True, check=False)

    def _has_changes(self, worktree_path: Path) -> bool:
        out = self._run(["git", "status", "--porcelain"], cwd=worktree_path)
        return bool(out.strip())

    def _branch_ahead_count(self, base_branch: str, compare_branch: str) -> int:
        out = self._run(["git", "-C", str(self.repo_root), "rev-list", "--left-right", "--count", f"{base_branch}...{compare_branch}"])
        # Output format: "<left_count>\t<right_count>"
        parts = out.replace("\t", " ").split()
        if len(parts) != 2:
            return 0
        return int(parts[1])

    def integrate(
        self,
        task_id: str,
        short_id: str,
        task_worktree_path: Path,
        target_branch: str,
        intent: str,
    ) -> IntegrationResult:
        task_branch = f"feature/task-{short_id}"
        commit_message = f"feat: {intent} (Florian Task #{task_id})"

        # Commit task branch if there are uncommitted changes.
        if self._has_changes(task_worktree_path):
            self._run(["git", "add", "-A"], cwd=task_worktree_path)
            self._run(["git", "commit", "-m", f"chore: task snapshot ({task_id})"], cwd=task_worktree_path)

        integration_path = self.runtime_dir / "worktrees" / f"__integration_{task_id}"
        if integration_path.exists():
            self._run(["git", "-C", str(self.repo_root), "worktree", "remove", "--force", str(integration_path)])

        self._run(["git", "-C", str(self.repo_root), "worktree", "add", "--force", str(integration_path), target_branch])

        try:
            ahead_count = self._branch_ahead_count(target_branch, task_branch)
            if ahead_count > 0:
                merge_proc = self._run_no_raise(["git", "merge", "--squash", task_branch], cwd=integration_path)
                if merge_proc.returncode not in (0, 1):
                    raise subprocess.CalledProcessError(
                        merge_proc.returncode,
                        ["git", "merge", "--squash", task_branch],
                        output=merge_proc.stdout,
                        stderr=merge_proc.stderr,
                    )
            # --allow-empty keeps lifecycle traceability even when no net file diff exists.
            self._run(["git", "commit", "--allow-empty", "-m", commit_message], cwd=integration_path)
            sha = self._run(["git", "rev-parse", "HEAD"], cwd=integration_path)
        finally:
            self._run(["git", "-C", str(self.repo_root), "worktree", "remove", "--force", str(integration_path)])

        return IntegrationResult(
            task_branch=task_branch,
            target_branch=target_branch,
            squash_commit_sha=sha,
            message=commit_message,
        )
