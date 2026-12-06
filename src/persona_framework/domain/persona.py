"""Persona definition and loader."""

import json
from pathlib import Path

from pydantic import BaseModel, Field


class Persona(BaseModel):
    name: str
    description: str
    communication_style: str
    behavioral_guidelines: list[str] = Field(default_factory=list)
    explicit_restrictions: list[str] = Field(default_factory=list)
    response_principles: list[str] = Field(default_factory=list)
    evaluation_criteria: list[str] = Field(default_factory=list)
    version: str = "1.0"


def load_persona(path: str | Path) -> Persona:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return Persona.model_validate(data)