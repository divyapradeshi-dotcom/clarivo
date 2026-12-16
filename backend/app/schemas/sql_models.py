from __future__ import annotations

import math
import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ResolvedDateRange(BaseModel):
    """Deterministic half-open [start_date, end_date_exclusive) date resolution result."""

    model_config = ConfigDict(extra="forbid")

    expression: str = Field(..., min_length=1)
    start_date: str | None = None
    end_date_exclusive: str | None = None
    timezone: str = Field(..., min_length=1)
    date_column: str | None = None
    requires_clarification: bool = False
    clarification_reason: str | None = None
    candidate_columns: list[str] = Field(default_factory=list)


class SQLGenerationResponse(BaseModel):
    """Structured SQL generation output from the LLM and validation pipeline."""

    model_config = ConfigDict(extra="forbid")

    sql: str = Field(
        default="",
        description="Generated read-only PostgreSQL SQL query. Empty when requires_clarification is True.",
    )
    explanation: str = Field(
        ...,
        min_length=1,
        description="Concise explanation of what the SQL query does or why clarification/rejection occurred.",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence score between 0.0 and 1.0.",
    )
    tables_used: list[str] = Field(default_factory=list)
    columns_used: list[str] = Field(default_factory=list)
    parameters: dict[str, Any] = Field(default_factory=dict)
    requires_clarification: bool = False
    clarification_reason: str | None = None

    @field_validator("explanation")
    @classmethod
    def _reject_blank_explanation(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field 'explanation' must not be empty or whitespace-only.")
        return stripped

    @field_validator("confidence")
    @classmethod
    def _validate_finite_confidence(cls, value: float) -> float:
        if math.isnan(value) or math.isinf(value):
            raise ValueError("Confidence must be a finite number between 0.0 and 1.0.")
        return value

    @model_validator(mode="after")
    def _validate_sql_presence(self) -> "SQLGenerationResponse":
        self.sql = self.sql.strip()
        if not self.requires_clarification and not self.sql:
            raise ValueError("Field 'sql' must not be empty when requires_clarification is False.")
        if self.requires_clarification and self.clarification_reason is not None:
            stripped_reason = self.clarification_reason.strip()
            self.clarification_reason = stripped_reason or None
        return self


class SQLGenerateRequest(BaseModel):
    """API request payload for POST /api/sql/generate."""

    model_config = ConfigDict(extra="forbid")

    conversation_id: uuid.UUID | None = Field(
        default=None,
        description="Optional existing conversation UUID to load context and resolved slots.",
    )
    question: str = Field(
        ...,
        min_length=1,
        description="Natural-language user question to convert to PostgreSQL SQL.",
    )
    schema_name: str = Field(
        default="public",
        min_length=1,
        description="PostgreSQL schema name to ground SQL generation.",
    )

    @field_validator("question", "schema_name")
    @classmethod
    def _reject_blank_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be empty or whitespace-only.")
        return stripped


class SQLValidateRequest(BaseModel):
    """API request payload for POST /api/sql/validate."""

    model_config = ConfigDict(extra="forbid")

    sql: str = Field(..., min_length=1, description="SQL query to validate.")
    schema_name: str = Field(
        default="public",
        min_length=1,
        description="Target PostgreSQL schema name for allowlist validation.",
    )
    parameters: dict[str, Any] = Field(
        default_factory=dict,
        description="Optional named query parameters.",
    )

    @field_validator("schema_name")
    @classmethod
    def _reject_blank_schema(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field 'schema_name' must not be empty or whitespace-only.")
        return stripped


class SQLValidationResult(BaseModel):
    """Structured SQL validation result from SQLGlot + allowlist validation."""

    model_config = ConfigDict(extra="forbid")

    is_valid: bool
    normalized_sql: str | None = None
    errors: list[str] = Field(default_factory=list)
    tables_used: list[str] = Field(default_factory=list)
    columns_used: list[str] = Field(default_factory=list)


class SQLExecuteRequest(BaseModel):
    """API request payload for POST /api/sql/execute."""

    model_config = ConfigDict(extra="forbid")

    sql: str = Field(..., min_length=1, description="Validated read-only SQL query to execute.")
    schema_name: str = Field(
        default="public",
        min_length=1,
        description="Target PostgreSQL schema name for allowlist validation.",
    )
    parameters: dict[str, Any] = Field(
        default_factory=dict,
        description="Named parameters bound safely during execution.",
    )

    @field_validator("schema_name")
    @classmethod
    def _reject_blank_schema(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field 'schema_name' must not be empty or whitespace-only.")
        return stripped


class SQLExecutionResult(BaseModel):
    """Structured result returned by the secure read-only SQL executor."""

    model_config = ConfigDict(extra="forbid")

    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = Field(..., ge=0)
    execution_time_ms: float = Field(..., ge=0.0)
    truncated: bool = False
    normalized_sql: str | None = None
