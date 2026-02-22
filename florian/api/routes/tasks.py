from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from florian.schemas.api import (
    ActionResponse,
    AnswerRequest,
    CreateTaskRequest,
    CreateTaskResponse,
    PlanCompleteRequest,
    QuestionRequest,
    GenerateSpecRequest,
    RunRequest,
    SpecApproveRequest,
    SpecCreateRequest,
)

router = APIRouter()


def _service(request: Request):
    return request.app.state.task_service


@router.post("/tasks", response_model=CreateTaskResponse)
def create_task(payload: CreateTaskRequest, request: Request) -> CreateTaskResponse:
    svc = _service(request)
    task = svc.create_task(
        intent=payload.intent,
        mode=payload.mode,
        executor=payload.executor,
        model=payload.model,
        target_branch=payload.target_branch,
    )
    return CreateTaskResponse(task_id=task.id, short_id=task.short_id, phase=task.phase, status=task.status)


@router.get("/tasks")
def list_tasks(request: Request) -> list[dict]:
    svc = _service(request)
    return [svc.task_to_dict(task) for task in svc.list_tasks()]


@router.get("/tasks/{task_id}")
def get_task(task_id: str, request: Request) -> dict:
    svc = _service(request)
    try:
        task = svc.get_task(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return svc.task_to_dict(task)


@router.get("/tasks/{task_id}/timeline")
def timeline(task_id: str, request: Request) -> list[dict]:
    svc = _service(request)
    try:
        svc.get_task(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return svc.timeline(task_id)


@router.get("/tasks/{task_id}/policies")
def policies(task_id: str, request: Request) -> list[dict]:
    svc = _service(request)
    try:
        svc.get_task(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return svc.policy_results(task_id)


@router.post("/tasks/{task_id}/plan/start", response_model=ActionResponse)
def start_plan(task_id: str, request: Request) -> ActionResponse:
    svc = _service(request)
    try:
        task = svc.transition(task_id, "start_plan")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ActionResponse(task_id=task.id, phase=task.phase, status=task.status)


@router.post("/tasks/{task_id}/questions")
def add_question(task_id: str, payload: QuestionRequest, request: Request) -> dict:
    svc = _service(request)
    try:
        return svc.add_question(task_id, payload.question, asked_by=payload.asked_by)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/tasks/{task_id}/questions")
def list_questions(task_id: str, request: Request) -> list[dict]:
    svc = _service(request)
    try:
        return svc.list_questions(task_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/answers")
def add_answer(task_id: str, payload: AnswerRequest, request: Request) -> dict:
    svc = _service(request)
    try:
        return svc.add_answer(task_id, payload.question_id, payload.answer, answered_by=payload.answered_by)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/tasks/{task_id}/answers")
def list_answers(task_id: str, request: Request) -> list[dict]:
    svc = _service(request)
    try:
        return svc.list_answers(task_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/tasks/{task_id}/clarifications")
def clarifications(task_id: str, request: Request) -> list[dict]:
    svc = _service(request)
    try:
        return svc.clarification_view(task_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/plan/complete", response_model=ActionResponse)
def complete_plan(task_id: str, payload: PlanCompleteRequest, request: Request) -> ActionResponse:
    svc = _service(request)
    try:
        task = svc.complete_plan(task_id, payload.markdown)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ActionResponse(task_id=task.id, phase=task.phase, status=task.status)


@router.post("/tasks/{task_id}/spec", response_model=ActionResponse)
def create_spec(task_id: str, payload: SpecCreateRequest, request: Request) -> ActionResponse:
    svc = _service(request)
    try:
        task = svc.create_spec(task_id, payload.markdown, payload.created_by_executor)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ActionResponse(task_id=task.id, phase=task.phase, status=task.status)


@router.post("/tasks/{task_id}/spec/generate")
def generate_spec(task_id: str, payload: GenerateSpecRequest, request: Request) -> dict:
    svc = _service(request)
    try:
        return svc.generate_spec_from_context(task_id, created_by_executor=payload.created_by_executor)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/spec/approve", response_model=ActionResponse)
def approve_spec(task_id: str, payload: SpecApproveRequest, request: Request) -> ActionResponse:
    svc = _service(request)
    try:
        task = svc.approve_spec(task_id, payload.actor, comment=payload.comment)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ActionResponse(task_id=task.id, phase=task.phase, status=task.status)


@router.post("/tasks/{task_id}/implementation/complete", response_model=ActionResponse)
def implementation_done(task_id: str, request: Request) -> ActionResponse:
    svc = _service(request)
    try:
        task = svc.mark_implementation_done(task_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ActionResponse(task_id=task.id, phase=task.phase, status=task.status)


@router.post("/tasks/{task_id}/implementation/run")
def implementation_run(task_id: str, payload: RunRequest, request: Request) -> dict:
    svc = _service(request)
    try:
        return svc.execute_implementation(task_id, payload.instruction, payload.command_override)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/verification/pass", response_model=ActionResponse)
def verification_pass(task_id: str, request: Request) -> ActionResponse:
    svc = _service(request)
    try:
        task = svc.mark_checks_passed(task_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ActionResponse(task_id=task.id, phase=task.phase, status=task.status)


@router.post("/tasks/{task_id}/verification/run")
def verification_run(task_id: str, payload: RunRequest, request: Request) -> dict:
    svc = _service(request)
    try:
        return svc.execute_verification(task_id, payload.instruction, payload.command_override)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/verification/fail", response_model=ActionResponse)
def verification_fail(task_id: str, request: Request) -> ActionResponse:
    svc = _service(request)
    try:
        task = svc.mark_checks_failed(task_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ActionResponse(task_id=task.id, phase=task.phase, status=task.status)


@router.post("/tasks/{task_id}/integration/complete", response_model=ActionResponse)
def integration_complete(task_id: str, request: Request) -> ActionResponse:
    svc = _service(request)
    try:
        task = svc.complete_integration(task_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ActionResponse(task_id=task.id, phase=task.phase, status=task.status)


@router.post("/tasks/{task_id}/cancel", response_model=ActionResponse)
def cancel_task(task_id: str, request: Request) -> ActionResponse:
    svc = _service(request)
    try:
        task = svc.cancel_task(task_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ActionResponse(task_id=task.id, phase=task.phase, status=task.status)
