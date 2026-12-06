"""Self-healing recovery and escalation hook."""

import sqlite3

from ..domain.enums import TaskStatus
from ..domain.task import Task
from ..persistence import dead_letter, task_repo
from . import logging as log


def recover(conn: sqlite3.Connection, task: Task) -> Task:
    """Return a stuck task to a runnable state and record the recovery."""
    if task.status == TaskStatus.IN_PROGRESS:
        task_repo.update_status(conn, task, TaskStatus.PENDING)
        task = task_repo.get_task(conn, task.id)
    log.info("recovery.applied", task_id=task.id)
    return task


def recover_due_dead_letters(conn: sqlite3.Connection) -> list[str]:
    """Reset tasks with due dead-letter rows to PENDING for a fresh attempt."""
    recovered: list[str] = []
    for row in dead_letter.retry_eligible(conn):
        task = task_repo.get_task(conn, row["task_id"])
        if task is not None and task.status == TaskStatus.FAILED:
            task_repo.update_status(conn, task, TaskStatus.PENDING)
            recovered.append(task.id)
            log.info("recovery.dead_letter", task_id=task.id)
    return recovered


def escalate(message: str) -> None:
    """Escalation hook (local log; replace with a real channel if needed)."""
    log.error("escalation", message=message)