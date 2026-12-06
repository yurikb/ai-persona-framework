from persona_framework.domain.enums import PersonaDecision


def test_persona_evaluator_consistent(runner):
    result = runner.persona_evaluator.evaluate(
        "A calm, precise answer with stated assumptions and no fabricated certainty."
    )
    assert result.decision == PersonaDecision.CONSISTENT
    assert 0.0 <= result.score <= 1.0