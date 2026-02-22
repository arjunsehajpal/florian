from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class CheckResult:
    name: str
    required: bool
    result: bool

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def compile_check(ok: bool) -> CheckResult:
    return CheckResult(name="compile_passed", required=True, result=ok)


def tests_check(ok: bool) -> CheckResult:
    return CheckResult(name="tests_passed", required=True, result=ok)


def lint_check(ok: bool, required: bool) -> CheckResult:
    return CheckResult(name="lint_passed", required=required, result=ok)
