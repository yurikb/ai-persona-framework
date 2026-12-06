from persona_framework.domain.persona import load_persona


def test_load_astra(settings):
    persona = load_persona(settings.persona_path)
    assert persona.name == "Astra"
    assert persona.communication_style
    assert persona.explicit_restrictions
    assert persona.evaluation_criteria