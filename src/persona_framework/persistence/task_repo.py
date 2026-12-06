"""Task repository with transition enforcement."""

import json
import sqlite3
import uuid
from datetime import datetime

from ..domain.enums import TaskStatus
from ..domain.errors import InvalidTransition
from ..domain.task import Task, can_transition, utcnow


def _row_to_task(row: sqlite3.Row) -> Task:
    return Task(
        id=row["id"],
        title=row["title"],
        description=row["description"] or "",
        type=row["type"],
        status=TaskStatus(row["status"]),
        payload=json.loads(row["payload_json"] or "{}"),
        attempts=row["attempts"],
        last_error=row["last_error"],
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


def create_task(
    conn: sqlite3.Connection,
    title: str,
    description: str = "",
    type: str = "general",
    payload: dict | None = None,
) -> Task:
    now = utcnow()
    task = Task(
        id=str(uuid.uuid4()),
        title=title,
        description=description,
        type=type,
        payload=payload or {},
        created_at=now,
        updated_at=now,
    )
    conn.execute(
        "INSERT INTO tasks (id,title,description,type,status,payload_json,attempts,last_error,created_at,updated_at)"
        " VALUES (?,?,?,?,?,?,?,?,?,?)",
        (
            task.id,
            task.title,
            task.description,
            task.type,
            task.status.value,
            json.dumps(task.payload),
            task.attempts,
            task.last_error,
            task.created_at.isoformat(),
            task.updated_at.isoformat(),
        ),
    )
    conn.commit()
    return task


def get_task(conn: sqlite3.Connection, task_id: str) -> Task | None:
    row = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    return _row_to_task(row) if row else None


def list_tasks(conn: sqlite3.Connection) -> list[Task]:
    rows = conn.execute("SELECT * FROM tasks ORDER BY created_at").fetchall()
    return [_row_to_task(row) for row in rows]


def update_status(conn: sqlite3.Connection, task: Task, new_status: TaskStatus) -> Task:
    if not can_transition(task.status, new_status):
        raise InvalidTransition(f"invalid transition {task.status.value} -> {new_status.value}")
    task.status = new_status
    task.updated_at = utcnow()
    conn.execute(
        "UPDATE tasks SET status=?, updated_at=? WHERE id=?",
        (task.status.value, task.updated_at.isoformat(), task.id),
    )
    conn.commit()
    return task


def set_attempts(
    conn: sqlite3.Connection,
    task: Task,
    attempts: int,
    last_error: str | None = None,
) -> Task:
    task.attempts = attempts
    task.last_error = last_error
    task.updated_at = utcnow()
    conn.execute(
        "UPDATE tasks SET attempts=?, last_error=?, updated_at=? WHERE id=?",
        (attempts, last_error, task.updated_at.isoformat(), task.id),
    )
    conn.commit()
    return task