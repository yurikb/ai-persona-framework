"""Rule-based model router with ordered provider fallback."""

from typing import Any

from pydantic import BaseModel

from ..domain.errors import AllProvidersFailedError
from .base import LLMProvider, LLMResult


class Route(BaseModel):
    provider: str
    model: str | None = None


class ModelRouter:
    def __init__(
        self,
        routes: dict[str, list[Route]],
        providers: dict[str, LLMProvider],
    ) -> None:
        self.routes = routes
        self.providers = providers
        self.last_provider: str | None = None

    def _candidates(self, task_type: str) -> list[Route]:
        return self.routes.get(task_type) or self.routes.get("default") or []

    def route(
        self,
        task_type: str,
        messages: list[dict[str, Any]],
        **kwargs: Any,
    ) -> LLMResult:
        errors: list[str] = []
        for route in self._candidates(task_type):
            provider = self.providers.get(route.provider)
            if provider is None or not provider.available():
                continue
            try:
                result = provider.complete(messages, model=route.model, **kwargs)
                self.last_provider = provider.name
                return result
            except Exception as exc:  # noqa: BLE001 - try next provider
                errors.append(f"{route.provider}: {exc}")
        raise AllProvidersFailedError(f"all providers failed for {task_type}: {errors}")

    def complete_json(
        self,
        task_type: str,
        messages: list[dict[str, Any]],
        *,
        schema: type[BaseModel],
        **kwargs: Any,
    ) -> BaseModel:
        errors: list[str] = []
        for route in self._candidates(task_type):
            provider = self.providers.get(route.provider)
            if provider is None or not provider.available():
                continue
            try:
                result = provider.complete_json(
                    messages, schema=schema, model=route.model, **kwargs
                )
                self.last_provider = provider.name
                return result
            except Exception as exc:  # noqa: BLE001 - try next provider
                errors.append(f"{route.provider}: {exc}")
        raise AllProvidersFailedError(f"all providers failed for {task_type}: {errors}")