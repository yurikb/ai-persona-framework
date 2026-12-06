"""Pending-approval recovery invariant (release blocker)."""

from fastapi.testclient import TestClient

from persona_framework.api.main import create_app
from persona_framework.domain.enums import PersonaDecision, TaskStatus
from persona_framework.domain.execution import PersonaEval
from persona_framework.persistence import execution_repo, idempotency, task_repo


class _Uncertain:
    def evaluate(self, content: str) -> PersonaEval:
        return PersonaEval(decision=PersonaDecision.UNCERTAIN, score=0.4, explanation="forced")


def _awaiting(runner):
    runner.persona_evaluator = _Uncertain()
    task = task_repo.create_task(runner.conn, "t", "synthetic", "general")
    rec = runner.run_task(task.id)
    assert rec.status == "awaiting_approval"
    return task, rec


def test_second_run_returns_pending_without_new_proposal(runner):
    task, first = _awaiting(runner)
    count = len(execution_repo.list_executions(runner.conn))
    second = runner.run_task(task.id)
    assert second.execution_id == first.execution_id
    assert second.status == "awaiting_approval"
    assert len(execution_repo.list_executions(runner.conn)) == count
    assert second.proposed_content == first.proposed_content == "mock response"
    # Still in progress, not reset to PENDING, no tool execution.
    assert task_repo.get_task(runner.conn, task.id).status == TaskStatus.IN_PROGRESS
    assert second.tool_invocations == []


def test_recovery_does_not_reset_pending_approval(runner):
    task, _ = _awaiting(runner)
    runner.run_task(task.id)  # must not recover/reset
    assert task_repo.get_task(runner.conn, task.id).status == TaskStatus.IN_PROGRESS
    pending = execution_repo.get_latest_by_status(runner.conn, task.id, "awaiting_approval")
    assert pending is not None


def test_approve_after_restart_resumes_original_proposal(runner):
    task, first = _awaiting(runner)
    from persona_framework.pipeline.runner import Runner

    runner2 = Runner(runner.settings)  # simulate restart
    rec = runner2.approve(task.id, approved=True, actor="reviewer")
    assert rec.status == "completed"
    assert rec.proposed_content == first.proposed_content == "mock response"
    assert rec.tool_invocations[0]["result"]["description"] == "mock response"


def test_genuine_interrupt_recovers_even_with_run_key(runner):
    # Interrupted mid-run: IN_PROGRESS, no pending approval, stale run key present.
    task = task_repo.create_task(runner.conn, "t", "d", "general")
    task_repo.update_status(runner.conn, task, TaskStatus.IN_PROGRESS)
    idempotency.check_and_set(runner.conn, f"run:{task.id}", 300)
    rec = runner.run_task(task.id)
    assert rec.status == "completed"
    assert task_repo.get_task(runner.conn, task.id).status == TaskStatus.COMPLETED


def test_api_run_while_pending_does_not_bypass_approval(settings, monkeypatch):
    from persona_framework.evaluation.persona_evaluator import PersonaEvaluator

    monkeypatch.setattr(
        PersonaEvaluator, "evaluate",
        lambda self, content: PersonaEval(
            decision=PersonaDecision.UNCERTAIN, score=0.4, explanation="forced"
        ),
    )
    client = TestClient(create_app(settings))
    created = client.post("/tasks", json={"title": "t", "description": "d"})
    task_id = created.json()["id"]

    first = client.post(f"/tasks/{task_id}/run")
    assert first.json()["status"] == "awaiting_approval"
    count = len(execution_repo.list_executions(client.app.state.runner.conn))

    second = client.post(f"/tasks/{task_id}/run")
    assert second.status_code in (200, 409)
    if second.status_code == 200:
        assert second.json()["status"] == "awaiting_approval"
    # No bypass: still in progress, no new execution.
    task = task_repo.get_task(client.app.state.runner.conn, task_id)
    assert task.status == TaskStatus.IN_PROGRESS
    assert len(execution_repo.list_executions(client.app.state.runner.conn)) == count

    approved = client.post(
        f"/tasks/{task_id}/approve", json={"decision": "approved", "actor": "x"}
    )
    assert approved.json()["status"] == "completed"
    assert approved.json()["proposed_content"] == "mock response"