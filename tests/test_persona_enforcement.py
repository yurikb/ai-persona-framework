"""Persona decision enforcement (P1.1/P1.2)."""

import json

from persona_framework.domain.enums import PersonaDecision, TaskStatus
from persona_framework.domain.execution import PersonaEval
from persona_framework.persistence import execution_repo, task_repo


class _FakePersonaEvaluator:
    def __init__(self, decision: PersonaDecision) -> None:
        self.decision = decision

    def evaluate(self, content: str) -> PersonaEval:
        return PersonaEval(decision=self.decision, score=0.5, explanation="forced")


def test_inconsistent_fails_closed(runner):
    runner.persona_evaluator = _FakePersonaEvaluator(PersonaDecision.INCONSISTENT)
    task = task_repo.create_task(runner.conn, "t", "d", "general")
    record = runner.run_task(task.id)
    assert record.status == "persona_inconsistent"
    assert task_repo.get_task(runner.conn, task.id).status == TaskStatus.FAILED
    # No tool invocation happened.
    assert record.tool_invocations == []


def test_uncertain_creates_checkpoint(runner):
    runner.persona_evaluator = _FakePersonaEvaluator(PersonaDecision.UNCERTAIN)
    task = task_repo.create_task(runner.conn, "t", "d", "general")
    record = runner.run_task(task.id)
    assert record.status == "awaiting_approval"
    assert record.proposed_content == "mock response"
    checkpoint = runner._checkpoint_path(task.id)
    data = json.loads(open(checkpoint, encoding="utf-8").read())
    assert data["proposed_content"] == "mock response"
    assert data["reason"] == "uncertain"
    assert data["persona_eval"]["decision"] == "uncertain"


def test_consistent_completes(runner):
    runner.persona_evaluator = _FakePersonaEvaluator(PersonaDecision.CONSISTENT)
    task = task_repo.create_task(runner.conn, "t", "d", "general")
    record = runner.run_task(task.id)
    assert record.status == "completed"
    assert record.proposed_content == "mock response"