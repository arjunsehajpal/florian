from __future__ import annotations

from florian.executors.adapters.base import ExecutionRequest, ExecutorAdapter, ExecutorCapabilities


class AmpAdapter(ExecutorAdapter):
    name = "amp"
    capabilities = ExecutorCapabilities(supports_model_override=True)

    def build_command(self, request: ExecutionRequest) -> list[str]:
        cmd = ["amp", "run", request.instruction]
        if request.model:
            cmd.extend(["--model", request.model])
        return cmd
