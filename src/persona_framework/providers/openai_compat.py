"""Optional real provider: any OpenAI-compatible chat completions endpoint.

Disabled unless an API key is configured. No secrets are hardcoded.
"""

import time
from typing import Any

from ..domain.errors import ProviderError
from .base import LLMProvider, LLMResult


class OpenAICompatProvider(LLMProvider):
    name = "openai"

    def __init__(self, api_key: str | None, base_url: str, model: str = "gpt-4o-mini") -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.model = model

    def available(self) -> bool:
        return bool(self.api_key)

    def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        model: str | None = None,
    ) -> LLMResult:
        if not self.available():
            raise ProviderError("openai provider has no api key configured")
        import httpx

        url = self.base_url.rstrip("/") + "/chat/completions"
        body = {
            "model": model or self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        started = time.time()
        try:
            response = httpx.post(
                url,
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=body,
                timeout=30.0,
            )
            response.raise_for_status()
            text = response.json()["choices"][0]["message"]["content"]
        except Exception as exc:  # noqa: BLE001 - normalize to ProviderError
            raise ProviderError(str(exc)) from exc
        return LLMResult(
            text=text,
            provider=self.name,
            model=model or self.model,
            latency_ms=int((time.time() - started) * 1000),
        )