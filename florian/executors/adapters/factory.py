from __future__ import annotations

from florian.executors.adapters.amp_adapter import AmpAdapter
from florian.executors.adapters.base import ExecutorAdapter
from florian.executors.adapters.claude_adapter import ClaudeAdapter
from florian.executors.adapters.codex_adapter import CodexAdapter


class ExecutorFactory:
    def __init__(self) -> None:
        self._registry: dict[str, type[ExecutorAdapter]] = {
            "codex": CodexAdapter,
            "claude": ClaudeAdapter,
            "amp": AmpAdapter,
        }

    def create(self, name: str) -> ExecutorAdapter:
        key = name.strip().lower()
        if key not in self._registry:
            raise ValueError(f"unsupported executor: {name}")
        return self._registry[key]()

    def list_supported(self) -> list[str]:
        return sorted(self._registry.keys())
