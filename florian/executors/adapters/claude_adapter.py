from __future__ import annotations

from florian.executors.adapters.base import ExecutionRequest, ExecutorAdapter, ExecutorCapabilities


class ClaudeAdapter(ExecutorAdapter):
    name = "claude"
    capabilities = ExecutorCapabilities(supports_model_override=True, supports_resume_session=True)

    def build_command(self, request: ExecutionRequest) -> list[str]:
        cmd = ["claude", "code", "--print", request.instruction]
        if request.model:
            cmd.extend(["--model", request.model])
        return cmd
