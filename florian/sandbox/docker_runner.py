from __future__ import annotations

import shlex
import subprocess
from pathlib import Path
from typing import Sequence


class DockerRunner:
    def __init__(self, image: str = "python:3.12-alpine", network: str = "none") -> None:
        self.image = image
        self.network = network

    def wrap(self, workspace_path: Path, command: Sequence[str]) -> list[str]:
        cmd = " ".join(shlex.quote(part) for part in command)
        return [
            "docker",
            "run",
            "--rm",
            "--network",
            self.network,
            "-v",
            f"{workspace_path}:/workspace",
            "-w",
            "/workspace",
            self.image,
            "sh",
            "-lc",
            cmd,
        ]

    @staticmethod
    def docker_available() -> bool:
        result = subprocess.run(["docker", "--version"], capture_output=True, text=True, check=False)
        return result.returncode == 0
