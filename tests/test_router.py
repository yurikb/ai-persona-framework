import pytest

from persona_framework.domain.errors import AllProvidersFailedError
from persona_framework.providers.base import LLMProvider
from persona_framework.providers.mock import MockProvider
from persona_framework.providers.router import ModelRouter, Route


class FailProvider(LLMProvider):
    name = "fail"
    model = "fail"

    def available(self) -> bool:
        return True

    def complete(self, messages, **kwargs):
        raise RuntimeError("boom")


def test_fallback_to_mock():
    router = ModelRouter(
        {"generate": [Route(provider="fail"), Route(provider="mock")]},
        {"fail": FailProvider(), "mock": MockProvider()},
    )
    result = router.route("generate", [{"role": "user", "content": "hi"}])
    assert result.provider == "mock"


def test_all_providers_fail():
    router = ModelRouter(
        {"generate": [Route(provider="fail")]},
        {"fail": FailProvider()},
    )
    with pytest.raises(AllProvidersFailedError):
        router.route("generate", [{"role": "user", "content": "hi"}])