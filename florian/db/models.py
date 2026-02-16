from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum


class Mode(StrEnum):
    SERENDIPITY = "SERENDIPITY"
    ENGINEER = "ENGINEER"


class Status(StrEnum):
    RUNNING = "RUNNING"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    READY_FOR_PR = "READY_FOR_PR"


class Phase(StrEnum):
    SPECIFY = "Specify"
    PLAN = "Plan"
    TASK = "Task"
    IMPLEMENTATION = "Implementation"
    VERIFICATION = "Verification"
    INTEGRATION = "Integration"
    READY_FOR_PR = "ReadyForPR"


@dataclass
class TaskRecord:
    id: str
    short_id: str
    intent: str
    mode: str
    phase: str
    status: str
    selected_executor: str
    selected_model: str | None
    target_branch: str
    worktree_path: str | None
    retry_count_current_phase: int
    retry_count_total: int
    created_at: str
    updated_at: str


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
