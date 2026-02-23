from __future__ import annotations

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from florian.api.routes import health, tasks, ws
from florian.config import Settings
from florian.db.repository import SQLiteRepository
from florian.executors.supervisor.loop import ExecutorSupervisor
from florian.gitops.integrator import GitIntegrator
from florian.policies.engine import PolicyEngine
from florian.sandbox.docker_runner import DockerRunner
from florian.sandbox.policy import SandboxPolicy
from florian.sandbox.worktree import WorktreeManager
from florian.services.task_service import TaskService
from florian.workflow.graph import PhaseEngine


def create_app(settings: Settings | None = None) -> FastAPI:
    app = FastAPI(title="Florian API", version="0.1.0")

    cfg = settings or Settings.from_env()
    cfg.ensure_runtime_dirs()

    repo = SQLiteRepository(db_path=cfg.db_path, runtime_dir=cfg.runtime_dir)
    worktree_manager = WorktreeManager(repo_root=cfg.repo_root, runtime_dir=cfg.runtime_dir)
    sandbox_policy = SandboxPolicy()
    docker_runner = DockerRunner(image=cfg.sandbox_docker_image, network=cfg.sandbox_network)
    integrator = GitIntegrator(repo_root=cfg.repo_root, runtime_dir=cfg.runtime_dir)
    policy_engine = PolicyEngine(require_lint=cfg.verification_require_lint)
    service = TaskService(
        repo=repo,
        phase_engine=PhaseEngine(),
        supervisor=ExecutorSupervisor(),
        worktree_manager=worktree_manager,
        sandbox_policy=sandbox_policy,
        docker_runner=docker_runner,
        git_integrator=integrator,
        policy_engine=policy_engine,
        sandbox_mode=cfg.sandbox_mode,
        verification_compile_command=cfg.verification_compile_command,
        verification_test_command=cfg.verification_test_command,
        verification_lint_command=cfg.verification_lint_command,
        max_retries=cfg.max_retries,
        run_timeout_seconds=cfg.run_timeout_seconds,
    )
    service.init_db()

    app.state.settings = cfg
    app.state.task_service = service

    app.include_router(health.router, prefix="/api/v1", tags=["health"])
    app.include_router(tasks.router, prefix="/api/v1", tags=["tasks"])
    app.include_router(ws.router, prefix="/api/v1", tags=["ws"])
    app.mount("/", StaticFiles(directory="ui", html=True), name="ui")
    return app


app = create_app()
