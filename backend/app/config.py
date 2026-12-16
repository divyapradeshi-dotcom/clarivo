from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

PROJECT_ROOT = Path(__file__).resolve().parents[2]
_FORBIDDEN_SQL_SCHEMAS = frozenset({"app", "pg_catalog", "information_schema", "pg_toast"})


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    APP_NAME: str = "Clarivo"
    FRONTEND_ORIGIN: str = "http://localhost:5173"

    POSTGRES_DB: str = "clarivo"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432

    BUSINESS_DB_USER: str = "app_readonly"
    APP_READONLY_PASSWORD: str

    APP_DB_USER: str = "app_user"
    APP_USER_PASSWORD: str

    # LLM Configuration
    LLM_PROVIDER: str = "gemini"
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-3.5-flash"
    LLM_TIMEOUT_SECONDS: float = 30.0
    LLM_MAX_RETRIES: int = 3

    # SQL Generation & Date Resolution Configuration
    SQL_GENERATION_MAX_RETRIES: int = 2
    SQL_GENERATION_TIMEOUT_SECONDS: float = 30.0
    APP_TIMEZONE: str = "Asia/Kolkata"

    # SQL Validation & Secure Execution Configuration
    SQL_STATEMENT_TIMEOUT_SECONDS: float = 10.0
    SQL_MAX_RESULT_ROWS: int = 1000
    SQL_ALLOWED_SCHEMAS: list[str] | str = ["public"]
    SQL_VALIDATION_ENABLED: bool = True

    @field_validator("FRONTEND_ORIGIN")
    @classmethod
    def _validate_frontend_origin(cls, value: str) -> str:
        origin = value.strip().rstrip("/")
        if origin == "*":
            raise ValueError("FRONTEND_ORIGIN must not be a wildcard.")
        if not origin.startswith(("http://", "https://")):
            raise ValueError("FRONTEND_ORIGIN must be an http(s) origin, e.g. http://localhost:5173.")
        return origin

    @field_validator("SQL_STATEMENT_TIMEOUT_SECONDS")
    @classmethod
    def _validate_statement_timeout(cls, value: float) -> float:
        if value <= 0 or value > 300:
            raise ValueError("SQL_STATEMENT_TIMEOUT_SECONDS must be > 0 and <= 300.")
        return float(value)

    @field_validator("SQL_MAX_RESULT_ROWS")
    @classmethod
    def _validate_max_result_rows(cls, value: int) -> int:
        if value < 1 or value > 100_000:
            raise ValueError("SQL_MAX_RESULT_ROWS must be between 1 and 100000.")
        return int(value)

    @field_validator("SQL_ALLOWED_SCHEMAS", mode="before")
    @classmethod
    def _validate_allowed_schemas(cls, value: Any) -> list[str]:
        if isinstance(value, str):
            raw_items = [item.strip() for item in value.split(",") if item.strip()]
        elif isinstance(value, (list, tuple, set)):
            raw_items = [str(item).strip() for item in value if str(item).strip()]
        else:
            raise ValueError("SQL_ALLOWED_SCHEMAS must be a list of schema names or comma-separated string.")

        if not raw_items:
            raise ValueError("SQL_ALLOWED_SCHEMAS must contain at least one schema.")

        normalized: list[str] = []
        for schema in raw_items:
            lowered = schema.lower()
            if lowered in _FORBIDDEN_SQL_SCHEMAS or lowered.startswith("pg_temp"):
                raise ValueError(f"Schema '{schema}' is forbidden in SQL_ALLOWED_SCHEMAS.")
            if lowered not in normalized:
                normalized.append(lowered)
        return normalized

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def business_database_url(self) -> URL:
        """SQLAlchemy URL for the read-only business database connection."""
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.BUSINESS_DB_USER,
            password=self.APP_READONLY_PASSWORD,
            host=self.POSTGRES_HOST,
            port=self.POSTGRES_PORT,
            database=self.POSTGRES_DB,
        )

    @property
    def app_database_url(self) -> URL:
        """SQLAlchemy URL for the read-write application database connection."""
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.APP_DB_USER,
            password=self.APP_USER_PASSWORD,
            host=self.POSTGRES_HOST,
            port=self.POSTGRES_PORT,
            database=self.POSTGRES_DB,
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
