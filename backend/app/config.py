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

    # Clerk Authentication (backend-only; never expose the secret key to the frontend)
    CLERK_SECRET_KEY: str | None = None
    CLERK_PUBLISHABLE_KEY: str | None = None
    CLERK_JWT_KEY: str | None = None
    CLERK_AUTHORIZED_PARTIES: list[str] | str = []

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

    # AI Data Assistant (/api/ask) Configuration
    ASK_MAX_ROWS: int = 1000
    ASK_STATEMENT_TIMEOUT_SECONDS: float = 5.0
    ASK_SQL_MAX_RETRIES: int = 2
    ASK_ANSWER_TIMEOUT_SECONDS: float = 15.0
    ASK_RATE_LIMIT_MAX_REQUESTS: int = 20
    ASK_RATE_LIMIT_WINDOW_SECONDS: int = 60
    ASK_ALLOWED_ROLES: list[str] | str = ["Admin", "Analyst", "Viewer", "Member"]
    ASK_ROLE_ALLOWED_TABLES: str = ""
    ASK_ALLOWED_TABLES: list[str] | str = [
        "customers",
        "sellers",
        "categories",
        "products",
        "orders",
        "order_items",
        "order_payments",
        "order_reviews",
        "geolocation",
    ]
    ASK_HIDDEN_COLUMNS: list[str] | str = [
        "password",
        "password_hash",
        "secret",
        "token",
        "api_key",
        "ssn",
        "credit_card",
        "card_number",
        "cvv",
        "bank_account",
    ]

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

    @staticmethod
    def _parse_string_list(value: Any, field_name: str, *, allow_empty: bool) -> list[str]:
        if isinstance(value, str):
            raw_items = [item.strip() for item in value.split(",") if item.strip()]
        elif isinstance(value, (list, tuple, set)):
            raw_items = [str(item).strip() for item in value if str(item).strip()]
        else:
            raise ValueError(f"{field_name} must be a list of strings or a comma-separated string.")
        if not raw_items and not allow_empty:
            raise ValueError(f"{field_name} must contain at least one value.")
        return list(dict.fromkeys(raw_items))

    @field_validator("ASK_ALLOWED_TABLES", mode="before")
    @classmethod
    def _validate_ask_allowed_tables(cls, value: Any) -> list[str]:
        return cls._parse_string_list(value, "ASK_ALLOWED_TABLES", allow_empty=False)

    @field_validator("ASK_HIDDEN_COLUMNS", mode="before")
    @classmethod
    def _validate_ask_hidden_columns(cls, value: Any) -> list[str]:
        if value is None:
            return []
        return cls._parse_string_list(value, "ASK_HIDDEN_COLUMNS", allow_empty=True)

    @field_validator("CLERK_JWT_KEY", mode="before")
    @classmethod
    def _normalize_clerk_jwt_key(cls, value: Any) -> Any:
        if isinstance(value, str):
            normalized = value.replace("\\n", "\n").strip()
            return normalized or None
        return value

    @field_validator("CLERK_AUTHORIZED_PARTIES", mode="before")
    @classmethod
    def _validate_clerk_authorized_parties(cls, value: Any) -> list[str]:
        if value is None:
            return []
        parties = cls._parse_string_list(value, "CLERK_AUTHORIZED_PARTIES", allow_empty=True)
        normalized: list[str] = []
        for party in parties:
            trimmed = party.strip().rstrip("/")
            if trimmed == "*":
                raise ValueError("CLERK_AUTHORIZED_PARTIES must not contain a wildcard origin.")
            if not trimmed.startswith(("http://", "https://")):
                raise ValueError(
                    "CLERK_AUTHORIZED_PARTIES entries must be http(s) origins, e.g. http://localhost:5173."
                )
            if trimmed not in normalized:
                normalized.append(trimmed)
        return normalized

    @field_validator("ASK_ROLE_ALLOWED_TABLES")
    @classmethod
    def _validate_ask_role_allowed_tables(cls, value: str) -> str:
        raw = value.strip()
        if not raw:
            return ""
        for entry in raw.split(";"):
            entry = entry.strip()
            if not entry:
                continue
            role, separator, tables = entry.partition(":")
            if not separator or not role.strip() or not tables.strip():
                raise ValueError(
                    "ASK_ROLE_ALLOWED_TABLES must use 'role:table1,table2;role2:table3' format."
                )
        return raw

    @field_validator("ASK_ALLOWED_ROLES", mode="before")
    @classmethod
    def _validate_ask_allowed_roles(cls, value: Any) -> list[str]:
        return cls._parse_string_list(value, "ASK_ALLOWED_ROLES", allow_empty=False)

    @field_validator("ASK_MAX_ROWS")
    @classmethod
    def _validate_ask_max_rows(cls, value: int) -> int:
        if value < 1 or value > 1000:
            raise ValueError("ASK_MAX_ROWS must be between 1 and 1000.")
        return int(value)

    @field_validator("ASK_STATEMENT_TIMEOUT_SECONDS", "ASK_ANSWER_TIMEOUT_SECONDS")
    @classmethod
    def _validate_ask_timeouts(cls, value: float) -> float:
        if value <= 0 or value > 300:
            raise ValueError("Ask timeout settings must be > 0 and <= 300.")
        return float(value)

    @field_validator("ASK_SQL_MAX_RETRIES")
    @classmethod
    def _validate_ask_sql_max_retries(cls, value: int) -> int:
        if value < 0 or value > 10:
            raise ValueError("ASK_SQL_MAX_RETRIES must be between 0 and 10.")
        return int(value)

    @field_validator("ASK_RATE_LIMIT_MAX_REQUESTS", "ASK_RATE_LIMIT_WINDOW_SECONDS")
    @classmethod
    def _validate_ask_rate_limits(cls, value: int) -> int:
        if value < 1:
            raise ValueError("Ask rate limit settings must be at least 1.")
        return int(value)

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def clerk_authorized_parties(self) -> list[str]:
        """Return Clerk authorized parties, defaulting to the configured frontend origin."""
        configured = list(self.CLERK_AUTHORIZED_PARTIES)
        if configured:
            return configured
        return [self.FRONTEND_ORIGIN]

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
