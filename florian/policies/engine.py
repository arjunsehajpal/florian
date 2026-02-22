from __future__ import annotations

from dataclasses import dataclass

from florian.policies.rules import CheckResult, compile_check, lint_check, tests_check


@dataclass(frozen=True)
class PolicyEvaluation:
    blocked: bool
    checks: list[CheckResult]

    def to_report(self) -> dict[str, object]:
        return {
            "blocked": self.blocked,
            "checks": [check.to_dict() for check in self.checks],
        }


class PolicyEngine:
    def __init__(self, require_lint: bool = False) -> None:
        self.require_lint = require_lint

    def evaluate(self, *, compile_ok: bool, tests_ok: bool, lint_ok: bool) -> PolicyEvaluation:
        checks = [
            compile_check(compile_ok),
            tests_check(tests_ok),
            lint_check(lint_ok, required=self.require_lint),
        ]
        blocked = any(check.required and not check.result for check in checks)
        return PolicyEvaluation(blocked=blocked, checks=checks)
