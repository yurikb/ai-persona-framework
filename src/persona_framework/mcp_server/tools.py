"""MCP task-management tools with validation and an allowlist."""

import sqlite3

from pydantic import BaseModel, Field, ValidationError

from ..domain.enums import TaskStatus
from ..domain.errors import ToolError
from ..persistence import task_repo

ALLOWED_ACTIONS = {
    "create_task",
    "list_tasks",
    "get_task",
    "update_task_status",
}


class CreateTaskArgs(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    type: str = "general"


class ListTasksArgs(BaseModel):
    status: TaskStatus | None = None


class GetTaskArgs(BaseModel):
    task_id: str = Field(min_length=1)


class UpdateStatusArgs(BaseModel):
    task_id: str = Field(min_length=1)
    status: TaskStatus


class CompleteTaskArgs(BaseModel):
    task_id: str = Field(min_length=1)


class ToolContext:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn


def create_task(ctx: ToolContext, args: dict) -> dict:
    parsed = CreateTaskArgs.model_validate(args)
    task = task_repo.create_task(ctx.conn, parsed.title, parsed.description, parsed.type)
    return task.model_dump(mode="json")


def list_tasks(ctx: ToolContext, args: dict) -> list[dict]:
    parsed = ListTasksArgs.model_validate(args or {})
    tasks = task_repo.list_tasks(ctx.conn)
    if parsed.status is not None:
        tasks = [t for t in tasks if t.status == parsed.status]
    return [t.model_dump(mode="json") for t in tasks]


def get_task(ctx: ToolContext, args: dict) -> dict:
    parsed = GetTaskArgs.model_validate(args)
    task = task_repo.get_task(ctx.conn, parsed.task_id)
    if task is None:
        raise ToolError(f"task not found: {parsed.task_id}")
    return task.model_dump(mode="json")


def update_task_status(ctx: ToolContext, args: dict) -> dict:
    parsed = UpdateStatusArgs.model_validate(args)
    # Completion is reserved for the pipeline (after safety + approval); MCP
    # task-management must not be able to bypass that guarantee.
    if parsed.status == TaskStatus.COMPLETED:
        raise ToolError("completion is only allowed through the execution pipeline")
    task = task_repo.get_task(ctx.conn, parsed.task_id)
    if task is None:
        raise ToolError(f"task not found: {parsed.task_id}")
    try:
        updated = task_repo.update_status(ctx.conn, task, parsed.status)
    except Exception as exc:  # noqa: BLE001 - normalize
        raise ToolError(str(exc)) from exc
    return updated.model_dump(mode="json")


def complete_task(ctx: ToolContext, args: dict) -> dict:
    parsed = CompleteTaskArgs.model_validate(args)
    task = task_repo.get_task(ctx.conn, parsed.task_id)
    if task is None:
        raise ToolError(f"task not found: {parsed.task_id}")
    try:
        updated = task_repo.update_status(ctx.conn, task, TaskStatus.COMPLETED)
    except Exception as exc:  # noqa: BLE001
        raise ToolError(str(exc)) from exc
    return updated.model_dump(mode="json")


_HANDLERS = {
    "create_task": create_task,
    "list_tasks": list_tasks,
    "get_task": get_task,
    "update_task_status": update_task_status,
}


def dispatch(ctx: ToolContext, name: str, args: dict) -> dict | list[dict]:
    if name not in ALLOWED_ACTIONS:
        raise ToolError(f"tool not allowed: {name}")
    handler = _HANDLERS[name]
    try:
        return handler(ctx, args or {})
    except ToolError:
        raise
    except ValidationError as exc:
        raise ToolError(f"invalid input for {name}: {exc}") from exc
    except Exception as exc:  # noqa: BLE001
        raise ToolError(f"{name} failed: {exc}") from exc