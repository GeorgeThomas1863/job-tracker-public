import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]
PROMPTS = Path(__file__).resolve().parent / "prompts"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore", case_sensitive=False)

    database_url: str
    anthropic_api_key: str
    site_password: str = Field(validation_alias="PW", min_length=1)
    frontend_port: int
    backend_port: int
    app_url: str = Field(default_factory=lambda data: f"http://localhost:{data['frontend_port']}")
    scrape_cron: str = "0 5 * * *"
    user_daily_ai_limit_usd: float = 1.0
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    email_from: str = "noreply@localhost"
    ai_mode: Literal["live", "fake"] = "live"

    def __init__(self, **values: object) -> None:
        values.setdefault("_env_file", os.environ.get("APP_ENV_FILE", ROOT / ".env"))
        super().__init__(**values)

    @property
    def app_origin(self) -> str:
        return self.app_url.rstrip("/")

    @property
    def postgres_dsn(self) -> str:
        return self.database_url.replace("postgresql+psycopg://", "postgresql://", 1)

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        if value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        if not value.startswith("postgresql+psycopg://"):
            raise ValueError("DATABASE_URL must use PostgreSQL with psycopg")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
