import math

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TextToSQLResponse(BaseModel):
    """Structured LLM response schema for Text-to-SQL generation."""

    model_config = ConfigDict(extra="forbid")

    intent: str = Field(
        ...,
        min_length=1,
        description="Short classification or summary of the user's query intent.",
    )
    sql: str | None = Field(
        default=None,
        description="Generated PostgreSQL query, or null if SQL cannot be generated.",
    )
    explanation: str = Field(
        ...,
        min_length=1,
        description="Concise explanation of the generated SQL or why SQL was not produced.",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Model confidence score between 0.0 and 1.0.",
    )

    @field_validator("intent", "explanation")
    @classmethod
    def _reject_blank_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be empty or whitespace-only.")
        return stripped

    @field_validator("sql")
    @classmethod
    def _normalize_sql(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped if stripped else None

    @field_validator("confidence")
    @classmethod
    def _validate_finite_confidence(cls, value: float) -> float:
        if math.isnan(value) or math.isinf(value):
            raise ValueError("Confidence must be a finite number between 0.0 and 1.0.")
        return value
