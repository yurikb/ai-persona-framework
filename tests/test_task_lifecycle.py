import pytest

from persona_framework.domain.enums import TaskStatus
from persona_framework.domain.errors import InvalidTransition
from persona_framework.persistence import task_repo


def test_create_and_valid_transitions(runner):
    task = task_repo.create_task(runner.conn, "title", "desc", "general")
    assert task.status == TaskStatus.PENDING
    task_repo.update_status(runner.conn, task, TaskStatus.IN_PROGRESS)
    task_repo.update_status(runner.conn, task, TaskStatus.COMPLETED)
    assert task_repo.get_task(runner.conn, task.id).status == TaskStatus.COMPLETED


def test_invalid_transition_rejected(runner):
    task = task_repo.create_task(runner.conn, "title", "desc", "general")
    task_repo.update_status(runner.conn, task, TaskStatus.IN_PROGRESS)
    task_repo.update_status(runner.conn, task, TaskStatus.COMPLETED)
    with pytest.raises(InvalidTransition):
        task_repo.update_status(runner.conn, task, TaskStatus.IN_PROGRESS)