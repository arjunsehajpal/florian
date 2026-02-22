from __future__ import annotations

from fastapi import APIRouter
from fastapi import Request

from florian.runtime.doctor import config_report, doctor_report, inspect_executors

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/executors")
def executors() -> list[dict]:
    return inspect_executors()


@router.get("/doctor")
def doctor(request: Request) -> dict:
    settings = request.app.state.settings
    return doctor_report(settings)


@router.get("/config")
def config(request: Request) -> dict:
    settings = request.app.state.settings
    return config_report(settings)
