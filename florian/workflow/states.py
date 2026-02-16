from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from florian.db.models import Mode, Phase


class Action(StrEnum):
    START_PLAN = "start_plan"
    COMPLETE_PLAN = "complete_plan"
    SPEC_CREATED = "spec_created"
    APPROVE_SPEC = "approve_spec"
    IMPLEMENTATION_DONE = "implementation_done"
    CHECKS_PASSED = "checks_passed"
    CHECKS_FAILED = "checks_failed"
    NEEDS_SPEC_CHANGE = "needs_spec_change"
    INTEGRATION_COMPLETED = "integration_completed"
    CANCEL = "cancel"
    FAIL = "fail"


@dataclass(frozen=True)
class TransitionContext:
    mode: str
    spec_approved: bool = False


class InvalidTransitionError(ValueError):
    pass


def next_phase(current: str, action: str, ctx: TransitionContext) -> Phase:
    phase = Phase(current)
    act = Action(action)

    if act in {Action.CANCEL, Action.FAIL}:
        raise InvalidTransitionError(f"{act} is a status transition, not a phase transition")

    mapping: dict[tuple[Phase, Action], Phase] = {
        (Phase.SPECIFY, Action.START_PLAN): Phase.PLAN,
        (Phase.PLAN, Action.COMPLETE_PLAN): Phase.TASK,
        (Phase.TASK, Action.SPEC_CREATED): Phase.TASK,
        (Phase.TASK, Action.APPROVE_SPEC): Phase.IMPLEMENTATION,
        (Phase.IMPLEMENTATION, Action.IMPLEMENTATION_DONE): Phase.VERIFICATION,
        (Phase.VERIFICATION, Action.CHECKS_PASSED): Phase.INTEGRATION,
        (Phase.VERIFICATION, Action.CHECKS_FAILED): Phase.IMPLEMENTATION,
        (Phase.VERIFICATION, Action.NEEDS_SPEC_CHANGE): Phase.TASK,
        (Phase.INTEGRATION, Action.INTEGRATION_COMPLETED): Phase.READY_FOR_PR,
    }

    if phase is Phase.TASK and act is Action.APPROVE_SPEC:
        if ctx.mode == Mode.ENGINEER and not ctx.spec_approved:
            raise InvalidTransitionError("Engineer mode requires explicit approved spec")

    if phase is Phase.TASK and act is Action.SPEC_CREATED and ctx.mode == Mode.SERENDIPITY:
        # Serendipity mode auto-advances after spec generation.
        return Phase.IMPLEMENTATION

    key = (phase, act)
    if key not in mapping:
        raise InvalidTransitionError(f"invalid transition: {phase} + {act}")
    return mapping[key]
