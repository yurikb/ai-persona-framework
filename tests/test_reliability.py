"""Reliability integration: dedup, locking, recovery, dead-letter, kill switch (P2)."""

import os

import pytest

import persona_framework.pipeline.runner as rmod
from persona_framework.domain.enums import TaskStatus
from persona_framework.domain.errors import KillSwitchActive, PersistenceError
from persona_framework.observability import kill_switch, recovery
from persona_framework.persistence import dead_letter, execution_repo, task_repo
from persona_framework.persistence.locks import file_lock as real_file_lock


def test_duplicate_execution_is_idempotent(runner):
    task = task_repo.create_task(runner.conn, "t", "d", "general")
    first = runner.run_task(task.id)
    count = len(execution_repo.list_executions(runner.conn))
    second = runner.run_task(task.id)
    assert second.execution_id == first.execution_id
    assert len(execution_repo.list_executions(runner.conn)) == count


def test_lock_is_held_during_run(runner, monkeypatch):
    seen = {}

    def fake_generate(router, task):
        seen["locked"] = os.path.exists(f"{runner.settings.db_path}.lock")
        return "mock response"

    monkeypatch.setattr(rmod.steps, "generate", fake_generate)
    task = task_repo.create_task(runner.conn, "t", "d", "general")
    runner.run_task(task.id)
    assert seen["locked"] is True


def test_lock_contention_blocks_run(runner, monkeypatch):
    monkeypatch.setattr(
        rmod, "file_lock", lambda path: real_file_lock(path, timeout=0.3, stale_after=60.0)
    )
    task = task_repo.create_task(runner.conn, "t", "d", "general")
    with real_file_lock(runner.settings.db_path, timeout=0.1, stale_after=60.0):
        with pytest.raises(PersistenceError):
            runner.run_task(task.id)


def test_restart_recovers_in_progress(runner):
    task = task_repo.create_task(runner.conn, "t", "d", "general")
    task_repo.update_status(runner.conn, task, TaskStatus.IN_PROGRESS)
    record = runner.run_task(task.id)  # stale in-progress is recovered then run
    assert record.status == "completed"
    assert task_repo.get_task(runner.conn, task.id).status == TaskStatus.COMPLETED


def test_dead_letter_retry_eligibility_and_recovery(runner):
    task = task_repo.create_task(runner.conn, "t", "d", "general")
    task_repo.update_status(runner.conn, task, TaskStatus.IN_PROGRESS)
    task_repo.update_status(runner.conn, task, TaskStatus.FAILED)
    dead_letter.enqueue_dead_letter(runner.conn, task.id, "boom", attempts=0, base_delay=0.0)
    eligible = dead_letter.retry_eligible(runner.conn)
    assert any(row["task_id"] == task.id for row in eligible)
    recovered = recovery.recover_due_dead_letters(runner.conn)
    assert task.id in recovered
    assert task_repo.get_task(runner.conn, task.id).status == TaskStatus.PENDING


def test_kill_switch_during_execution(runner):
    task = task_repo.create_task(runner.conn, "t", "d", "general")
    task_repo.update_status(runner.conn, task, TaskStatus.IN_PROGRESS)
    kill_switch.activate(runner.settings)
    try:
        with pytest.raises(KillSwitchActive):
            runner.run_task(task.id)
    finally:
        kill_switch.clear(runner.settings)


def test_concurrent_run_executes_once(runner):
    from concurrent.futures import ThreadPoolExecutor

    task = task_repo.create_task(runner.conn, "t", "d", "general")
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda _: runner.run_task(task.id), range(2)))
    # No duplicate execution, checkpoint/state preserved.
    assert len(execution_repo.list_executions(runner.conn)) == 1
    assert task_repo.get_task(runner.conn, task.id).status == TaskStatus.COMPLETED