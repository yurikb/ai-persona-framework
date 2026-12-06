"""Application settings loaded from environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    llm_provider: str = "mock"
    your_llm_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"

    persona_path: str = "data/personas/astra.json"
    db_path: str = "data/framework.db"
    audit_dir: str = "audit"

    retry_max_attempts: int = 3
    retry_base_delay: float = 0.5
    idempotency_ttl_s: int = 300

    approval_timeout_s: int = 0
    cors_origins: str = "http://localhost"
    tz: str = "UTC"


def get_settings() -> Settings:
    return Settings()