"""LLM provider interface."""

import json
from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel


class LLMResult(BaseModel):
    text: str
    provider: str
    model: str
    attempts: int = 1
    latency_ms: int = 0


class LLMProvider(ABC):
    name: str = "base"
    model: str = "base-1"

    @abstractmethod
    def available(self) -> bool:
        """Return True if the provider can serve requests."""

    @abstractmethod
    def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        model: str | None = None,
    ) -> LLMResult:
        """Produce a text completion."""

    def complete_json(
        self,
        messages: list[dict[str, Any]],
        *,
        schema: type[BaseModel],
        **kwargs: Any,
    ) -> BaseModel:
        """Produce a JSON completion validated against ``schema``."""
        result = self.complete(messages, **kwargs)
        data = json.loads(result.text)
        return schema.model_validate(data)