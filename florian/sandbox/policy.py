from __future__ import annotations

from pathlib import Path
from typing import Sequence


class SandboxPolicyError(ValueError):
    pass


class SandboxPolicy:
    def __init__(self, blocked_tokens: Sequence[str] | None = None) -> None:
        self.blocked_tokens = tuple(blocked_tokens or ("..", "sudo", "docker", "--privileged"))

    def validate_workspace(self, workspace_path: Path, runtime_worktrees_root: Path) -> None:
        workspace_abs = workspace_path.resolve()
        root_abs = runtime_worktrees_root.resolve()
        if root_abs not in workspace_abs.parents and workspace_abs != root_abs:
            raise SandboxPolicyError(f"workspace path {workspace_abs} is outside allowed root {root_abs}")

    def validate_command(self, command: Sequence[str]) -> None:
        joined = " ".join(command)
        for token in self.blocked_tokens:
            if token in joined:
                raise SandboxPolicyError(f"command blocked by sandbox policy token: {token}")
