from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from florian.db.models import Phase, Status, TaskRecord
from florian.db.repository import SQLiteRepository
from florian.executors.supervisor.loop import ExecutorSupervisor, SupervisorRequest
from florian.workflow.graph import Action, PhaseEngine, TransitionContext


class TaskService:
    def __init__(
        self,
        repo: SQLiteRepository,
        phase_engine: PhaseEngine,
        supervisor: ExecutorSupervisor,
        max_retries: int = 3,
        run_timeout_seconds: int = 1800,
    ) -> None:
        self.repo = repo
        self.phase_engine = phase_engine
        self.supervisor = supervisor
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
        return self.repo.create_task(intent=intent, mode=mode, selected_executor=executor, selected_model=model, target_branch=target_branch)

    def list_tasks(self) -> list[TaskRecord]:
        return self.repo.list_tasks()

    def get_task(self, task_id: str) -> TaskRecord:
        return self.repo.get_task(task_id)

    def add_question(self, task_id: str, question: str, asked_by: str = "agent") -> dict[str, Any]:
        return self.repo.add_question(task_id, question, asked_by)

    def add_answer(self, task_id: str, question_id: int, answer: str, answered_by: str = "user") -> dict[str, Any]:
        return self.repo.add_answer(task_id, question_id, answer, answered_by)

    def complete_plan(self, task_id: str, plan_markdown: str) -> TaskRecord:
        self.repo.create_plan_version(task_id, plan_markdown)
        return self.transition(task_id, Action.COMPLETE_PLAN)

    def create_spec(self, task_id: str, spec_markdown: str, created_by_executor: str = "agent") -> TaskRecord:
        self.repo.create_spec_version(task_id, spec_markdown, created_by_executor)
        return self.transition(task_id, Action.SPEC_CREATED)

    def approve_spec(self, task_id: str, actor: str, comment: str | None = None) -> TaskRecord:
        latest = self.repo.latest_spec_version(task_id)
        if latest is None:
            raise ValueError("cannot approve spec before creating one")
        self.repo.approve_spec(task_id, latest, actor=actor, approved=True, comment=comment)
        return self.transition(task_id, Action.APPROVE_SPEC, spec_approved=True)

    def execute_implementation(self, task_id: str, instruction: str, command_override: list[str] | None = None) -> dict[str, Any]:
        task = self.repo.get_task(task_id)
        if task.phase != Phase.IMPLEMENTATION:
            raise ValueError(f"task must be in Implementation phase, got {task.phase}")

        workspace = Path(task.worktree_path or (self.repo.runtime_dir / "worktrees" / task_id))
        workspace.mkdir(parents=True, exist_ok=True)

        predicted_cmd = command_override or [task.selected_executor, "exec", instruction]
        run = self.repo.start_task_run(task_id, phase="IMPLEMENTATION", executor=task.selected_executor, model=task.selected_model, command=predicted_cmd)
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
                command_override=command_override,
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

        workspace = Path(task.worktree_path or (self.repo.runtime_dir / "worktrees" / task_id))
        workspace.mkdir(parents=True, exist_ok=True)

        predicted_cmd = command_override or [task.selected_executor, "exec", instruction]
        run = self.repo.start_task_run(task_id, phase="VERIFICATION", executor=task.selected_executor, model=task.selected_model, command=predicted_cmd)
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
                command_override=command_override,
            ),
            on_log=_on_log,
        )

        self.repo.complete_task_run(task_id, run_id, result.status, result.exit_code, result.summary)

        checks_ok = result.status == "success"
        report = {
            "checks": [{"name": "command_exit_zero", "required": True, "result": checks_ok}],
            "summary": result.summary,
        }
        self.repo.create_policy_result(task_id, run_id, blocked=not checks_ok, report=report)

        if checks_ok:
            updated = self.transition(task_id, Action.CHECKS_PASSED)
        else:
            updated = self.mark_checks_failed(task_id)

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

    def mark_implementation_done(self, task_id: str) -> TaskRecord:
        return self.transition(task_id, Action.IMPLEMENTATION_DONE)

    def mark_checks_passed(self, task_id: str) -> TaskRecord:
        return self.transition(task_id, Action.CHECKS_PASSED)

    def mark_checks_failed(self, task_id: str) -> TaskRecord:
        task = self.repo.increment_retry(task_id)
        if task.retry_count_current_phase > self.max_retries:
            return self.transition(task_id, Action.NEEDS_SPEC_CHANGE)
        return self.transition(task_id, Action.CHECKS_FAILED)

    def complete_integration(self, task_id: str) -> TaskRecord:
        task = self.transition(task_id, Action.INTEGRATION_COMPLETED)
        self.repo.append_event(task_id, "TASK_READY_FOR_PR", {"phase": Phase.READY_FOR_PR})
        return task

    def cancel_task(self, task_id: str) -> TaskRecord:
        return self._set_status(task_id, Status.CANCELLED)

    def fail_task(self, task_id: str) -> TaskRecord:
        return self._set_status(task_id, Status.FAILED)

    def timeline(self, task_id: str) -> list[dict[str, Any]]:
        return self.repo.list_events(task_id)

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
