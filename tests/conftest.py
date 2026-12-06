"""Shared pytest fixtures."""

import pathlib

import pytest

from persona_framework.config import Settings
from persona_framework.pipeline.runner import Runner

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
PERSONA_PATH = PROJECT_ROOT / "data" / "personas" / "astra.json"


@pytest.fixture()
def settings(tmp_path) -> Settings:
    return Settings(
        llm_provider="mock",
        persona_path=str(PERSONA_PATH),
        db_path=str(tmp_path / "test.db"),
        audit_dir=str(tmp_path / "audit"),
        retry_max_attempts=3,
        retry_base_delay=0.0,
        cors_origins="http://localhost",
    )


@pytest.fixture()
def runner(settings) -> Runner:
    return Runner(settings)