"""Approval validity, resume and dedup (P1.3-P1.6)."""

import pytest

from persona_framework.domain.enums import PersonaDecision, TaskStatus
from persona_framework.domain.errors import PersistenceError
from persona_framework.domain.execution import PersonaEval
from persona_framework.persistence import execution_repo, task_repo


class _Uncertain:
    def evaluate(self, content: str) -> PersonaEval:
        return PersonaEval(decision=PersonaDecision.UNCERTAIN, score=0.4, explanation="forced")


def _awaiting(runner):
    runner.persona_evaluator = _Uncertain()
    task = task_repo.create_task(runner.conn, "orig", "task.description-not-used", "general")
    rec = runner.run_task(task.id)
    assert rec.status == "awaiting_approval"
    return task


def test_reject_marks_failed(runner):
    task = _awaiting(runner)
    rec = runner.approve(task.id, approved=False, actor="alice")
    assert rec.status == "rejected"
    assert rec.approval.decision.value == "rejected"
    assert task_repo.get_task(runner.conn, task.id).status == TaskStatus.FAILED


def test_approve_resumes_exact_proposal(runner):
    task = _awaiting(runner)
    rec = runner.approve(task.id, approved=True, actor="bob")
    assert rec.status == "completed"
    # Resumed the stored proposal, not task.description.
    assert rec.proposed_content == "mock response"
    created = rec.tool_invocations[0]["result"]
    assert created["description"] == "mock response"


def test_approve_unrelated_task_rejected(runner):
    other = task_repo.create_task(runner.conn, "other", "d", "general")
    with pytest.raises(PersistenceError):
        runner.approve(other.id, approved=True, actor="x")  # pending, not awaiting


def test_approve_completed_task_rejected(runner):
    runner.persona_evaluator = _Uncertain()
    task = task_repo.create_task(runner.conn, "t", "d", "general")
    runner.run_task(task.id)
    runner.approve(task.id, approved=True, actor="x")
    with pytest.raises(PersistenceError):
        runner.approve(task.id, approved=True, actor="x")  # already completed


def test_repeated_approval_rejected(runner):
    task = _awaiting(runner)
    runner.approve(task.id, approved=True, actor="x")
    with pytest.raises(PersistenceError):
        runner.approve(task.id, approved=True, actor="x")


def test_approval_persisted_after_checkpoint(runner):
    task = _awaiting(runner)
    # A fresh Runner (simulating restart) sees the persisted checkpoint.
    from persona_framework.pipeline.runner import Runner

    runner2 = Runner(runner.settings)
    rec = runner2.approve(task.id, approved=True, actor="carol")
    assert rec.status == "completed"
    assert rec.proposed_content == "mock response"


def test_approval_timeout_auto_rejects(runner):
    import json

    task = _awaiting(runner)
    # Backdate the checkpoint inside the stored record JSON.
    row = runner.conn.execute(
        "SELECT record_json FROM executions WHERE task_id=? AND status='awaiting_approval'",
        (task.id,),
    ).fetchone()
    data = json.loads(row["record_json"])
    data["created_at"] = "2000-01-01T00:00:00+00:00"
    runner.conn.execute(
        "UPDATE executions SET record_json=? WHERE task_id=? AND status='awaiting_approval'",
        (json.dumps(data), task.id),
    )
    runner.conn.commit()
    runner.settings.approval_timeout_s = 60
    rec = runner.approve(task.id, approved=True, actor="dave")
    assert rec.status == "approval_expired"
    assert task_repo.get_task(runner.conn, task.id).status == TaskStatus.FAILED