from __future__ import annotations

import pytest

from florian.db.models import Mode, Phase
from florian.workflow.graph import InvalidTransitionError, PhaseEngine, TransitionContext
from florian.workflow.states import Action


def test_state_machine_happy_path_serendipity() -> None:
    engine = PhaseEngine()
    ctx = TransitionContext(mode=Mode.SERENDIPITY, spec_approved=False)

    assert engine.transition(Phase.SPECIFY, Action.START_PLAN, ctx) == Phase.PLAN
    assert engine.transition(Phase.PLAN, Action.COMPLETE_PLAN, ctx) == Phase.TASK
    assert engine.transition(Phase.TASK, Action.SPEC_CREATED, ctx) == Phase.IMPLEMENTATION
    assert engine.transition(Phase.IMPLEMENTATION, Action.IMPLEMENTATION_DONE, ctx) == Phase.VERIFICATION
    assert engine.transition(Phase.VERIFICATION, Action.CHECKS_PASSED, ctx) == Phase.INTEGRATION
    assert engine.transition(Phase.INTEGRATION, Action.INTEGRATION_COMPLETED, ctx) == Phase.READY_FOR_PR


def test_engineer_requires_approved_spec() -> None:
    engine = PhaseEngine()
    with pytest.raises(InvalidTransitionError):
        engine.transition(Phase.TASK, Action.APPROVE_SPEC, TransitionContext(mode=Mode.ENGINEER, spec_approved=False))

    assert (
        engine.transition(Phase.TASK, Action.APPROVE_SPEC, TransitionContext(mode=Mode.ENGINEER, spec_approved=True))
        == Phase.IMPLEMENTATION
    )
