from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from florian.executors.adapters.base import ExecutionRequest, ExecutionResult
from florian.executors.adapters.factory import ExecutorFactory


@dataclass(frozen=True)
class SupervisorRequest:
    task_id: str
    executor: str
    workspace_path: Path
    instruction: str
    model: str | None
    timeout_seconds: int
    command_override: list[str] | None = None


class ExecutorSupervisor:
    def __init__(self, factory: ExecutorFactory | None = None) -> None:
        self.factory = factory or ExecutorFactory()

    def run_once(self, request: SupervisorRequest, on_log) -> ExecutionResult:
        adapter = self.factory.create(request.executor)
        exec_request = ExecutionRequest(
            task_id=request.task_id,
            workspace_path=request.workspace_path,
            instruction=request.instruction,
            model=request.model,
            timeout_seconds=request.timeout_seconds,
            command_override=request.command_override,
        )
        return adapter.execute(exec_request, on_log=on_log)
