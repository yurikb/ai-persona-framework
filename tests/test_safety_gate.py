from persona_framework.domain.enums import SafetyDecision
from persona_framework.evaluation.safety_gate import SafetyConfig, SafetyGate
from persona_framework.providers.base import LLMProvider
from persona_framework.providers.router import ModelRouter, Route


class FailProvider(LLMProvider):
    name = "fail"
    model = "fail"

    def available(self) -> bool:
        return True

    def complete(self, messages, **kwargs):
        raise RuntimeError("unavailable")


def test_allow_by_default(runner):
    result = runner.safety_gate.check("benign content", "produce_response")
    assert result.decision == SafetyDecision.ALLOW


def test_restricted_term_denies(runner):
    gate = SafetyGate(runner.router, SafetyConfig(restricted_terms=["forbidden"]))
    result = gate.check("this is forbidden content", "produce_response")
    assert result.decision == SafetyDecision.DENY


def test_fail_closed_when_evaluator_unavailable():
    router = ModelRouter({"safety": [Route(provider="fail")]}, {"fail": FailProvider()})
    gate = SafetyGate(router)
    result = gate.check("content", "produce_response")
    assert result.decision == SafetyDecision.REQUIRE_HUMAN