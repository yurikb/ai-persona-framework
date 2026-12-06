"""Deterministic, offline mock provider (default)."""

import enum
from typing import Any, get_args, get_origin, Union

from pydantic import BaseModel

from .base import LLMProvider, LLMResult


def _unwrap(annotation: Any) -> Any:
    if get_origin(annotation) is Union:
        args = [a for a in get_args(annotation) if a is not type(None)]
        return args[0] if args else str
    return annotation


def _default(annotation: Any) -> Any:
    annotation = _unwrap(annotation)
    origin = get_origin(annotation)
    if origin in (list, set, tuple):
        (inner,) = get_args(annotation) or (str,)
        return [_default(inner)]
    if isinstance(annotation, type) and issubclass(annotation, enum.Enum):
        return list(annotation)[0].value
    if annotation is bool:
        return True
    if annotation is int:
        return 1
    if annotation is float:
        return 0.9
    if annotation is dict:
        return {}
    return "mock"


class MockProvider(LLMProvider):
    """Deterministic offline provider.

    This provider is intentionally deterministic and is NOT a valid real safety or
    persona evaluation. It exists only to exercise the pipeline offline. Callers that
    require a genuine evaluation must treat mock output as untrusted (fail closed).
    """

    name = "mock"
    model = "mock-1"
    is_mock = True

    def available(self) -> bool:
        return True

    def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        model: str | None = None,
    ) -> LLMResult:
        return LLMResult(text="mock response", provider=self.name, model=model or self.model)

    def complete_json(
        self,
        messages: list[dict[str, Any]],
        *,
        schema: type[BaseModel],
        **kwargs: Any,
    ) -> BaseModel:
        data = {name: _default(field.annotation) for name, field in schema.model_fields.items()}
        return schema.model_validate(data)