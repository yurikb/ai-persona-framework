"""Self-healing recovery and escalation hook."""

import sqlite3

from ..domain.enums import TaskStatus
from ..domain.task import Task
from ..persistence import task_repo
from . import logging as log


def recover(conn: sqlite3.Connection, task: Task) -> Task:
    """Return a stuck task to a runnable state and record the recovery."""
    if task.status == TaskStatus.IN_PROGRESS:
        task_repo.update_status(conn, task, TaskStatus.PENDING)
        task = task_repo.get_task(conn, task.id)
    log.info("recovery.applied", task_id=task.id)
    return task


def escalate(message: str) -> None:
    """Escalation hook (local log; replace with a real channel if needed)."""
    log.error("escalation", message=message)