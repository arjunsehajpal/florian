from __future__ import annotations

from florian.db.models import Phase
from florian.workflow.states import Action, InvalidTransitionError, TransitionContext, next_phase


class PhaseEngine:
    def transition(self, current_phase: str, action: str, context: TransitionContext) -> Phase:
        try:
            return next_phase(current_phase, action, context)
        except InvalidTransitionError:
            raise
        except Exception as exc:
            raise InvalidTransitionError(str(exc)) from exc


__all__ = ["PhaseEngine", "Action", "TransitionContext", "InvalidTransitionError"]
