import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

IntentCategory = Literal[
    "sql_query",
    "schema_question",
    "general_conversation",
    "unsafe_request",
]


class IntentAnalysis(BaseModel):
    """Structured intent classification output for a user request."""

    model_config = ConfigDict(extra="forbid")

    intent: IntentCategory = Field(
        ...,
        description="Classified intent category for the user's natural-language request.",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Model confidence score between 0.0 and 1.0.",
    )
    explanation: str = Field(
        ...,
        min_length=1,
        description="Concise explanation of why the request was assigned this intent.",
    )
    requires_database: bool = Field(
        ...,
        description="Whether handling the request requires database access or schema context.",
    )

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


class IntentAnalyzeRequest(BaseModel):
    """API request payload for intent analysis."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(
        ...,
        min_length=1,
        description="Natural-language user question or request to classify.",
    )
    schema_name: str = Field(
        default="public",
        min_length=1,
        description="Optional PostgreSQL schema name for optional schema context.",
    )

    @field_validator("question", "schema_name")
    @classmethod
    def _reject_blank_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be empty or whitespace-only.")
        return stripped
