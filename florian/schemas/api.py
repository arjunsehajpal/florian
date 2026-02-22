from __future__ import annotations

from pydantic import BaseModel, Field


class CreateTaskRequest(BaseModel):
    intent: str = Field(min_length=1)
    mode: str = "SERENDIPITY"
    executor: str = "codex"
    model: str | None = None
    target_branch: str = "main"


class CreateTaskResponse(BaseModel):
    task_id: str
    short_id: str
    phase: str
    status: str


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1)
    asked_by: str = "agent"


class AnswerRequest(BaseModel):
    question_id: int
    answer: str = Field(min_length=1)
    answered_by: str = "user"


class PlanCompleteRequest(BaseModel):
    markdown: str = Field(min_length=1)


class SpecCreateRequest(BaseModel):
    markdown: str = Field(min_length=1)
    created_by_executor: str = "agent"


class SpecApproveRequest(BaseModel):
    actor: str = Field(min_length=1)
    comment: str | None = None


class ActionResponse(BaseModel):
    task_id: str
    phase: str
    status: str


class RunRequest(BaseModel):
    instruction: str = Field(min_length=1)
    command_override: list[str] | None = None


class GenerateSpecRequest(BaseModel):
    created_by_executor: str = "agent"
