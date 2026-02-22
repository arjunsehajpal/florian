from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from florian.db.models import Mode, Phase, Status, TaskRecord
from florian.db.repository import SQLiteRepository
from florian.executors.supervisor.loop import ExecutorSupervisor, SupervisorRequest
from florian.gitops.integrator import GitIntegrator
from florian.policies.engine import PolicyEngine
from florian.sandbox.docker_runner import DockerRunner
from florian.sandbox.policy import SandboxPolicy
from florian.sandbox.worktree import WorktreeManager
from florian.workflow.graph import Action, PhaseEngine, TransitionContext


class TaskService:
    def __init__(
        self,
        repo: SQLiteRepository,
        phase_engine: PhaseEngine,
        supervisor: ExecutorSupervisor,
        worktree_manager: WorktreeManager,
        sandbox_policy: SandboxPolicy,
        docker_runner: DockerRunner,
        git_integrator: GitIntegrator,
        policy_engine: PolicyEngine,
        sandbox_mode: str = "local",
        verification_compile_command: str = "true",
        verification_test_command: str = "true",
        verification_lint_command: str = "true",
        max_retries: int = 3,
        run_timeout_seconds: int = 1800,
    ) -> None:
        self.repo = repo
        self.phase_engine = phase_engine
        self.supervisor = supervisor
        self.worktree_manager = worktree_manager
        self.sandbox_policy = sandbox_policy
        self.docker_runner = docker_runner
        self.git_integrator = git_integrator
        self.policy_engine = policy_engine
        self.sandbox_mode = sandbox_mode
        self.verification_compile_command = verification_compile_command
        self.verification_test_command = verification_test_command
        self.verification_lint_command = verification_lint_command
        self.max_retries = max_retries
        self.run_timeout_seconds = run_timeout_seconds

    def init_db(self) -> None:
        self.repo.init_db()

    def create_task(
        self,
        intent: str,
        mode: str,
        executor: str,
        model: str | None,
        target_branch: str,
    ) -> TaskRecord:
        task = self.repo.create_task(intent=intent, mode=mode, selected_executor=executor, selected_model=model, target_branch=target_branch)
        info = self.worktree_manager.ensure_task_worktree(task.id, task.short_id, target_branch)
        self.repo.append_event(task.id, "TASK_WORKTREE_READY", {"path": str(info.path), "branch": info.branch})
        return self.repo.get_task(task.id)

    def list_tasks(self) -> list[TaskRecord]:
        return self.repo.list_tasks()

    def get_task(self, task_id: str) -> TaskRecord:
        return self.repo.get_task(task_id)

    def add_question(self, task_id: str, question: str, asked_by: str = "agent") -> dict[str, Any]:
        return self.repo.add_question(task_id, question, asked_by)

    def add_answer(self, task_id: str, question_id: int, answer: str, answered_by: str = "user") -> dict[str, Any]:
        return self.repo.add_answer(task_id, question_id, answer, answered_by)

    def list_questions(self, task_id: str) -> list[dict[str, Any]]:
        return self.repo.list_questions(task_id)

    def list_answers(self, task_id: str) -> list[dict[str, Any]]:
        return self.repo.list_answers(task_id)

    def clarification_view(self, task_id: str) -> list[dict[str, Any]]:
        questions = self.repo.list_questions(task_id)
        answers = self.repo.list_answers(task_id)
        by_qid: dict[int, list[dict[str, Any]]] = {}
        for answer in answers:
            by_qid.setdefault(int(answer["question_id"]), []).append(answer)
        out: list[dict[str, Any]] = []
        for question in questions:
            qid = int(question["id"])
            out.append({**question, "answers": by_qid.get(qid, [])})
        return out

    def complete_plan(self, task_id: str, plan_markdown: str) -> TaskRecord:
        self.repo.create_plan_version(task_id, plan_markdown)
        task = self.repo.get_task(task_id)
        if task.phase == Phase.PLAN:
            return self.transition(task_id, Action.COMPLETE_PLAN)
        # Plan refinement while in Task phase should not force a phase transition.
        if task.phase == Phase.TASK:
            self.repo.append_event(task_id, "TASK_PLAN_REFINED", {"phase": task.phase})
            return self.repo.get_task(task_id)
        raise ValueError(f"complete_plan not allowed in phase {task.phase}")

    def create_spec(self, task_id: str, spec_markdown: str, created_by_executor: str = "agent") -> TaskRecord:
        self.repo.create_spec_version(task_id, spec_markdown, created_by_executor)
        return self.transition(task_id, Action.SPEC_CREATED)

    def generate_spec_from_context(self, task_id: str, created_by_executor: str = "agent") -> dict[str, Any]:
        task = self.repo.get_task(task_id)
        if task.phase != Phase.TASK:
            raise ValueError(f"spec generation allowed only in Task phase, got {task.phase}")

        plan = self.repo.latest_plan(task_id)
        clarifications = self.clarification_view(task_id)

        lines: list[str] = []
        lines.append(f"# Spec: {task.intent}")
        lines.append("")
        lines.append("## Task")
        lines.append(task.intent)
        lines.append("")
        lines.append("## Context Sources")
        lines.append("- agents.md")
        lines.append("- project.md")
        if plan:
            lines.append(f"- plan version: v{plan['version']}")
        lines.append("")
        lines.append("## Clarifications")
        if clarifications:
            for idx, qa in enumerate(clarifications, start=1):
                lines.append(f"{idx}. Q: {qa['question']}")
                if qa["answers"]:
                    for answer in qa["answers"]:
                        lines.append(f"   - A: {answer['answer']}")
                else:
                    lines.append("   - A: <pending>")
        else:
            lines.append("- none")
        lines.append("")
        lines.append("## Acceptance Criteria")
        lines.append("- [ ] Implementation satisfies clarified requirements.")
        lines.append("- [ ] Verification checks pass.")
        lines.append("")
        lines.append("## Notes")
        lines.append("- Generated by Florian Task phase API.")
        markdown = "\n".join(lines) + "\n"

        updated = self.create_spec(task_id, markdown, created_by_executor=created_by_executor)
        latest_version = self.repo.latest_spec_version(task_id)
        return {
            "task": self.task_to_dict(updated),
            "spec_version": latest_version,
            "markdown": markdown,
        }

    def approve_spec(self, task_id: str, actor: str, comment: str | None = None) -> TaskRecord:
        latest = self.repo.latest_spec_version(task_id)
        if latest is None:
            raise ValueError("cannot approve spec before creating one")
        self.repo.approve_spec(task_id, latest, actor=actor, approved=True, comment=comment)
        return self.transition(task_id, Action.APPROVE_SPEC, spec_approved=True)

    def _resolve_workspace_and_command(self, task: TaskRecord, instruction: str, command_override: list[str] | None) -> tuple[Path, list[str]]:
        workspace = Path(task.worktree_path or (self.repo.runtime_dir / "worktrees" / task.id))
        workspace.mkdir(parents=True, exist_ok=True)

        command = command_override or [task.selected_executor, "exec", instruction]
        self.sandbox_policy.validate_workspace(workspace, self.repo.runtime_dir / "worktrees")
        self.sandbox_policy.validate_command(command)

        if self.sandbox_mode == "docker":
            if not DockerRunner.docker_available():
                raise RuntimeError("sandbox_mode=docker but docker is not available")
            command = self.docker_runner.wrap(workspace, command)
        return workspace, command

    def execute_implementation(self, task_id: str, instruction: str, command_override: list[str] | None = None) -> dict[str, Any]:
        task = self.repo.get_task(task_id)
        if task.phase != Phase.IMPLEMENTATION:
            raise ValueError(f"task must be in Implementation phase, got {task.phase}")

        workspace, command = self._resolve_workspace_and_command(task, instruction, command_override)

        run = self.repo.start_task_run(task_id, phase="IMPLEMENTATION", executor=task.selected_executor, model=task.selected_model, command=command)
        run_id = run["id"]

        def _on_log(stream_name: str, line: str) -> None:
            self.repo.append_task_log(task_id, run_id, stream_name, line)

        result = self.supervisor.run_once(
            SupervisorRequest(
                task_id=task_id,
                executor=task.selected_executor,
                workspace_path=workspace,
                instruction=instruction,
                model=task.selected_model,
                timeout_seconds=self.run_timeout_seconds,
                command_override=command,
            ),
            on_log=_on_log,
        )

        self.repo.complete_task_run(task_id, run_id, result.status, result.exit_code, result.summary)

        diff_text = "" if result.status != "success" else f"# simulated diff for run {run_id}\n"
        self.repo.create_run_diff(task_id, run_id, diff_text)

        if result.status == "success":
            updated = self.transition(task_id, Action.IMPLEMENTATION_DONE)
        else:
            updated = self._set_status(task_id, Status.FAILED)

        return {
            "task": self.task_to_dict(updated),
            "run_id": run_id,
            "result": {
                "status": result.status,
                "exit_code": result.exit_code,
                "summary": result.summary,
                "duration_seconds": result.duration_seconds,
            },
        }

    def execute_verification(self, task_id: str, instruction: str, command_override: list[str] | None = None) -> dict[str, Any]:
        task = self.repo.get_task(task_id)
        if task.phase != Phase.VERIFICATION:
            raise ValueError(f"task must be in Verification phase, got {task.phase}")

        compile_cmd = ["sh", "-lc", self.verification_compile_command]
        test_cmd = command_override or ["sh", "-lc", self.verification_test_command]
        lint_cmd = ["sh", "-lc", self.verification_lint_command]

        compile_res = self._run_single_verification_check(task, instruction=f"{instruction} [compile]", command_override=compile_cmd)
        tests_res = self._run_single_verification_check(task, instruction=f"{instruction} [tests]", command_override=test_cmd)
        lint_res = self._run_single_verification_check(task, instruction=f"{instruction} [lint]", command_override=lint_cmd)

        compile_ok = compile_res["result"]["status"] == "success"
        tests_ok = tests_res["result"]["status"] == "success"
        lint_ok = lint_res["result"]["status"] == "success"

        evaluation = self.policy_engine.evaluate(compile_ok=compile_ok, tests_ok=tests_ok, lint_ok=lint_ok)
        anchor_run_id = int(lint_res["run_id"])
        self.repo.create_policy_result(task_id, anchor_run_id, blocked=evaluation.blocked, report=evaluation.to_report())

        if not evaluation.blocked:
            updated = self.transition(task_id, Action.CHECKS_PASSED)
        else:
            updated = self.mark_checks_failed(task_id)

        return {
            "task": self.task_to_dict(updated),
            "run_id": anchor_run_id,
            "result": {
                "status": "success" if not evaluation.blocked else "failed",
                "exit_code": 0 if not evaluation.blocked else 1,
                "summary": "verification checks passed" if not evaluation.blocked else "verification checks failed",
                "duration_seconds": (
                    float(compile_res["result"]["duration_seconds"])
                    + float(tests_res["result"]["duration_seconds"])
                    + float(lint_res["result"]["duration_seconds"])
                ),
            },
            "checks": evaluation.to_report()["checks"],
        }

    def _run_single_verification_check(self, task: TaskRecord, instruction: str, command_override: list[str]) -> dict[str, Any]:
        workspace, command = self._resolve_workspace_and_command(task, instruction, command_override)
        run = self.repo.start_task_run(task.id, phase="VERIFICATION", executor=task.selected_executor, model=task.selected_model, command=command)
        run_id = run["id"]

        def _on_log(stream_name: str, line: str) -> None:
            self.repo.append_task_log(task.id, run_id, stream_name, line)

        result = self.supervisor.run_once(
            SupervisorRequest(
                task_id=task.id,
                executor=task.selected_executor,
                workspace_path=workspace,
                instruction=instruction,
                model=task.selected_model,
                timeout_seconds=self.run_timeout_seconds,
                command_override=command,
            ),
            on_log=_on_log,
        )
        self.repo.complete_task_run(task.id, run_id, result.status, result.exit_code, result.summary)
        return {
            "run_id": run_id,
            "result": {
                "status": result.status,
                "exit_code": result.exit_code,
                "summary": result.summary,
                "duration_seconds": result.duration_seconds,
            },
        }

    def mark_implementation_done(self, task_id: str) -> TaskRecord:
        return self.transition(task_id, Action.IMPLEMENTATION_DONE)

    def mark_checks_passed(self, task_id: str) -> TaskRecord:
        return self.transition(task_id, Action.CHECKS_PASSED)

    def mark_checks_failed(self, task_id: str) -> TaskRecord:
        task = self.repo.increment_retry(task_id)
        if task.retry_count_current_phase > self.max_retries:
            if task.mode == Mode.SERENDIPITY:
                self.repo.update_task_mode(task_id, Mode.ENGINEER)
                self.repo.append_event(task_id, "TASK_ESCALATED_TO_ENGINEER", {"reason": "verification_retries_exhausted"})
            return self.transition(task_id, Action.NEEDS_SPEC_CHANGE)
        return self.transition(task_id, Action.CHECKS_FAILED)

    def complete_integration(self, task_id: str) -> TaskRecord:
        task = self.repo.get_task(task_id)
        run_id = self.repo.latest_run_id(task_id)
        if run_id is None:
            raise ValueError("cannot integrate task without at least one run")

        result = self.git_integrator.integrate(
            task_id=task.id,
            short_id=task.short_id,
            task_worktree_path=Path(task.worktree_path or (self.repo.runtime_dir / "worktrees" / task.id)),
            target_branch=task.target_branch,
            intent=task.intent,
        )
        self.repo.create_integration_record(
            task_id=task.id,
            task_run_id=run_id,
            task_branch=result.task_branch,
            target_branch=result.target_branch,
            squash_commit_sha=result.squash_commit_sha,
            message=result.message,
        )

        transitioned = self.transition(task_id, Action.INTEGRATION_COMPLETED)
        self.repo.append_event(task_id, "TASK_READY_FOR_PR", {"phase": Phase.READY_FOR_PR})
        return transitioned

    def cancel_task(self, task_id: str) -> TaskRecord:
        return self._set_status(task_id, Status.CANCELLED)

    def fail_task(self, task_id: str) -> TaskRecord:
        return self._set_status(task_id, Status.FAILED)

    def timeline(self, task_id: str) -> list[dict[str, Any]]:
        return self.repo.list_events(task_id)

    def policy_results(self, task_id: str) -> list[dict[str, Any]]:
        return self.repo.list_policy_results(task_id)

    def transition(self, task_id: str, action: Action | str, spec_approved: bool = False) -> TaskRecord:
        task = self.repo.get_task(task_id)
        ctx = TransitionContext(mode=task.mode, spec_approved=spec_approved)
        phase = self.phase_engine.transition(task.phase, str(action), ctx)
        return self.repo.update_task_phase(task_id, phase)

    def _set_status(self, task_id: str, status: Status) -> TaskRecord:
        task = self.repo.get_task(task_id)
        if task.status == status:
            return task
        updated = self.repo.update_task_phase(task_id, Phase(task.phase), status=status)
        self.repo.append_event(task_id, "TASK_STATUS_CHANGED", {"status": status})
        return updated

    @staticmethod
    def task_to_dict(task: TaskRecord) -> dict[str, Any]:
        return asdict(task)
