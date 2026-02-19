from __future__ import annotations

from fastapi import FastAPI

from florian.api.routes import health, tasks
from florian.config import Settings
from florian.db.repository import SQLiteRepository
from florian.executors.supervisor.loop import ExecutorSupervisor
from florian.services.task_service import TaskService
from florian.workflow.graph import PhaseEngine


def create_app(settings: Settings | None = None) -> FastAPI:
    app = FastAPI(title="Florian API", version="0.1.0")

    cfg = settings or Settings.from_env()
    cfg.ensure_runtime_dirs()

    repo = SQLiteRepository(db_path=cfg.db_path, runtime_dir=cfg.runtime_dir)
    service = TaskService(
        repo=repo,
        phase_engine=PhaseEngine(),
        supervisor=ExecutorSupervisor(),
        max_retries=cfg.max_retries,
        run_timeout_seconds=cfg.run_timeout_seconds,
    )
    service.init_db()

    app.state.settings = cfg
    app.state.task_service = service

    app.include_router(health.router, prefix="/api/v1", tags=["health"])
    app.include_router(tasks.router, prefix="/api/v1", tags=["tasks"])
    return app


app = create_app()
