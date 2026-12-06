"""Safety + provider behavior: ALLOW/DENY/REQUIRE_HUMAN, fail-closed (P3)."""

import pytest

from persona_framework.config import Settings
from persona_framework.domain.enums import SafetyDecision, TaskStatus
from persona_framework.domain.errors import AllProvidersFailedError, ProviderError
from persona_framework.evaluation.safety_gate import SafetyConfig, SafetyGate
from persona_framework.pipeline.runner import Runner
from persona_framework.providers.base import LLMProvider, LLMResult
from persona_framework.providers.router import ModelRouter, Route

PROJECT_ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]
PERSONA_PATH = PROJECT_ROOT / "data" / "personas" / "astra.json"


class _FailProvider(LLMProvider):
    name = "fail"
    model = "fail"

    def available(self) -> bool:
        return True

    def complete(self, messages, **kwargs):
        raise ProviderError("timeout")


class _MalformedProvider(LLMProvider):
    name = "mal"
    model = "mal"

    def available(self) -> bool:
        return True

    def complete(self, messages, **kwargs):
        return LLMResult(text="not json", provider="mal", model="mal")


def _gate(provider):
    router = ModelRouter({"safety": [Route(provider=provider.name)]}, {provider.name: provider})
    return SafetyGate(router)


def test_allow_default(runner):
    assert runner.safety_gate.check("benign", "produce_response").decision == SafetyDecision.ALLOW


def test_deny_restricted_term(runner):
    gate = SafetyGate(runner.router, SafetyConfig(restricted_terms=["forbidden"]))
    assert gate.check("forbidden", "produce_response").decision == SafetyDecision.DENY


def test_require_human_on_provider_failure():
    gate = _gate(_FailProvider())
    assert gate.check("x", "produce_response").decision == SafetyDecision.REQUIRE_HUMAN


def test_require_human_on_malformed_output():
    gate = _gate(_MalformedProvider())
    assert gate.check("x", "produce_response").decision == SafetyDecision.REQUIRE_HUMAN


def test_mock_not_accepted_when_real_expected():
    from persona_framework.providers.mock import MockProvider

    gate = _gate(MockProvider())
    gate.allow_mock = False
    assert gate.check("x", "produce_response").decision == SafetyDecision.REQUIRE_HUMAN


def test_persona_evaluator_failure_fails_closed(settings):
    runner = Runner(settings)

    class _Boom:
        def evaluate(self, content):
            raise AllProvidersFailedError("persona down")

    runner.persona_evaluator = _Boom()
    from persona_framework.persistence import task_repo

    task = task_repo.create_task(runner.conn, "t", "d", "general")
    record = runner.run_task(task.id)
    assert record.status == "failed"
    assert task_repo.get_task(runner.conn, task.id).status == TaskStatus.FAILED


def test_production_failure_does_not_fall_back_to_mock(tmp_path):
    settings = Settings(
        llm_provider="openai",
        your_llm_api_key=None,
        persona_path=str(PERSONA_PATH),
        db_path=str(tmp_path / "prod.db"),
        audit_dir=str(tmp_path / "audit"),
        retry_max_attempts=1,
        retry_base_delay=0.0,
    )
    runner = Runner(settings)
    assert runner.safety_gate.allow_mock is False
    from persona_framework.persistence import task_repo

    task = task_repo.create_task(runner.conn, "t", "d", "general")
    record = runner.run_task(task.id)
    # Mock may serve generation, but persona/safety have no real provider -> fail closed.
    assert record.status == "failed"
    assert task_repo.get_task(runner.conn, task.id).status == TaskStatus.FAILED