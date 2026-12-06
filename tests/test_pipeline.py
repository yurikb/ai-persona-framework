import pytest

from persona_framework.domain.enums import TaskStatus
from persona_framework.domain.errors import KillSwitchActive
from persona_framework.observability import kill_switch
from persona_framework.persistence import task_repo


def test_happy_path_completes(runner):
    task = task_repo.create_task(runner.conn, "t", "d", "general")
    record = runner.run_task(task.id)
    assert record.status == "completed"
    assert task_repo.get_task(runner.conn, task.id).status == TaskStatus.COMPLETED


def test_kill_switch_aborts(runner):
    kill_switch.activate(runner.settings)
    task = task_repo.create_task(runner.conn, "t", "d", "general")
    with pytest.raises(KillSwitchActive):
        runner.run_task(task.id)
    kill_switch.clear(runner.settings)