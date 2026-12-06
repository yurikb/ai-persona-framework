"""LLM provider interface."""

import json
from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel, ValidationError

from ..domain.errors import ModelOutputError


class LLMResult(BaseModel):
    text: str
    provider: str
    model: str
    attempts: int = 1
    latency_ms: int = 0


class LLMProvider(ABC):
    name: str = "base"
    model: str = "base-1"
    is_mock: bool = False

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
        """Produce a JSON completion validated against ``schema``.

        Raises ``ModelOutputError`` for malformed JSON or schema-invalid output so
        callers can fail closed instead of crashing on a raw decode error.
        """
        result = self.complete(messages, **kwargs)
        try:
            data = json.loads(result.text)
        except json.JSONDecodeError as exc:
            raise ModelOutputError(f"provider returned invalid JSON: {exc}") from exc
        try:
            return schema.model_validate(data)
        except ValidationError as exc:
            raise ModelOutputError(f"provider output failed {schema.__name__}: {exc}") from exc