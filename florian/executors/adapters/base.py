from __future__ import annotations

import os
import queue
import subprocess
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Sequence


LogCallback = Callable[[str, str], None]


@dataclass(frozen=True)
class ExecutorCapabilities:
    supports_json_output: bool = False
    supports_resume_session: bool = False
    supports_allowed_tools: bool = False
    supports_non_interactive_mode: bool = True
    supports_model_override: bool = False


@dataclass(frozen=True)
class ExecutionRequest:
    task_id: str
    workspace_path: Path
    instruction: str
    model: str | None = None
    timeout_seconds: int = 1800
    env: dict[str, str] | None = None
    command_override: Sequence[str] | None = None


@dataclass
class ExecutionResult:
    status: str
    exit_code: int | None
    summary: str
    generated_files: list[str] = field(default_factory=list)
    diff_path: str | None = None
    check_results: dict[str, bool] | None = None
    session_id: str | None = None
    duration_seconds: float = 0.0


class ExecutorAdapter(ABC):
    name: str
    capabilities: ExecutorCapabilities

    @abstractmethod
    def build_command(self, request: ExecutionRequest) -> list[str]:
        raise NotImplementedError

    def execute(self, request: ExecutionRequest, on_log: LogCallback | None = None) -> ExecutionResult:
        command = list(request.command_override) if request.command_override else self.build_command(request)
        env = os.environ.copy()
        if request.env:
            env.update(request.env)

        start = time.monotonic()
        lines: queue.Queue[tuple[str, str]] = queue.Queue()
        process: subprocess.Popen[str] | None = None

        def _reader(stream_name: str, stream) -> None:
            for line in iter(stream.readline, ""):
                lines.put((stream_name, line))
            lines.put((stream_name, "__EOF__"))

        try:
            process = subprocess.Popen(
                command,
                cwd=str(request.workspace_path),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
                bufsize=1,
            )
        except FileNotFoundError:
            duration = time.monotonic() - start
            return ExecutionResult(
                status="crashed",
                exit_code=None,
                summary=f"executor binary not found for command: {command}",
                duration_seconds=duration,
            )

        stdout_thread = threading.Thread(target=_reader, args=("stdout", process.stdout), daemon=True)
        stderr_thread = threading.Thread(target=_reader, args=("stderr", process.stderr), daemon=True)
        stdout_thread.start()
        stderr_thread.start()

        eof_seen = {"stdout": False, "stderr": False}
        timed_out = False

        while True:
            elapsed = time.monotonic() - start
            if elapsed > request.timeout_seconds:
                timed_out = True
                process.kill()
                break

            try:
                stream_name, line = lines.get(timeout=0.05)
                if line == "__EOF__":
                    eof_seen[stream_name] = True
                else:
                    if on_log:
                        on_log(stream_name, line)
            except queue.Empty:
                pass

            if process.poll() is not None and eof_seen["stdout"] and eof_seen["stderr"]:
                break

        exit_code = process.poll()
        duration = time.monotonic() - start

        if timed_out:
            return ExecutionResult(
                status="timeout",
                exit_code=exit_code,
                summary=f"execution timed out after {request.timeout_seconds}s",
                duration_seconds=duration,
            )

        status = "success" if exit_code == 0 else "failed"
        return ExecutionResult(
            status=status,
            exit_code=exit_code,
            summary=f"command exited with code {exit_code}",
            duration_seconds=duration,
        )
