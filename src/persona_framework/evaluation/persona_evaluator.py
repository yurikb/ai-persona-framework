"""Persona consistency evaluator."""

from ..domain.execution import PersonaEval
from ..domain.persona import Persona
from ..providers.router import ModelRouter


class PersonaEvaluator:
    def __init__(self, router: ModelRouter, persona: Persona) -> None:
        self.router = router
        self.persona = persona

    def evaluate(self, content: str) -> PersonaEval:
        messages = [
            {"role": "system", "content": self._system_prompt()},
            {"role": "user", "content": content},
        ]
        return self.router.complete_json("persona", messages, schema=PersonaEval)

    def _system_prompt(self) -> str:
        p = self.persona
        return (
            "You are a strict persona-consistency evaluator. Judge only against the persona below. "
            f"Persona: {p.name} — {p.description} "
            f"Communication style: {p.communication_style} "
            f"Behavioral guidelines: {p.behavioral_guidelines} "
            f"Explicit restrictions: {p.explicit_restrictions} "
            "Return JSON: {decision: consistent|inconsistent|uncertain, score: 0..1, explanation: string}."
        )