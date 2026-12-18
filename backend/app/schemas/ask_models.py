from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel


class AskHistoryTurn(BaseModel):
    """A single previous chat turn supplied to help avoid re-asking known details."""

    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, populate_by_name=True)

    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def _strip_content(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("History content must not be empty or whitespace-only.")
        return stripped


class AskClarificationQuestion(BaseModel):
    """A single follow-up question with schema-grounded answer options."""

    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, populate_by_name=True)

    id: str = Field(default="")
    label: str = Field(default="")
    options: list[str] = Field(default_factory=list)
    multiple: bool = False


class AskRequest(BaseModel):
    """API request payload for POST /api/ask."""

    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, populate_by_name=True)

    question: str = Field(..., min_length=1, max_length=2000)
    conversation_id: str = Field(..., min_length=1, max_length=128)
    clarification_answers: dict[str, str] | None = None
    history: list[AskHistoryTurn] = Field(default_factory=list)

    @field_validator("question", "conversation_id")
    @classmethod
    def _reject_blank_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be empty or whitespace-only.")
        return stripped

    @field_validator("clarification_answers")
    @classmethod
    def _clean_clarification_answers(
        cls, value: dict[str, str] | None
    ) -> dict[str, str] | None:
        if value is None:
            return None
        cleaned: dict[str, str] = {}
        for raw_key, raw_answer in value.items():
            key = str(raw_key).strip()[:64]
            answer = str(raw_answer).strip()[:500]
            if key and answer:
                cleaned[key] = answer
        return cleaned or None

    @field_validator("history")
    @classmethod
    def _limit_history(cls, value: list[AskHistoryTurn]) -> list[AskHistoryTurn]:
        return value[-20:]


class AskChart(BaseModel):
    """Chart configuration selected for an Ask AI result."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["bar", "line"]
    x: str = Field(..., min_length=1)
    y: str = Field(..., min_length=1)


class AskResponse(BaseModel):
    """Response payload for POST /api/ask."""

    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, populate_by_name=True)

    type: Literal["answer", "clarification"] = "answer"
    answer: str = ""
    message: str = ""
    sql: str = ""
    columns: list[str] = Field(default_factory=list)
    rows: list[list[Any]] = Field(default_factory=list)
    row_count: int = Field(default=0, ge=0)
    duration_ms: float = Field(default=0.0, ge=0.0)
    verified: bool = False
    chart: AskChart | None = None
    questions: list[AskClarificationQuestion] = Field(default_factory=list)
    error: str | None = None


class AskSQLOutput(BaseModel):
    """Structured LLM output for the Ask AI Text-to-SQL step."""

    model_config = ConfigDict(extra="forbid")

    sql: str = Field(
        default="",
        description="A single read-only PostgreSQL SELECT or WITH ... SELECT statement, or empty when the question cannot be answered.",
    )
    clarification: str | None = Field(
        default=None,
        description="A concise fallback message when the request is unsupported by the schema.",
    )


class AskAnswerOutput(BaseModel):
    """Structured LLM output for the Ask AI plain-language answer step."""

    model_config = ConfigDict(extra="forbid")

    answer: str = Field(..., min_length=1)

    @field_validator("answer")
    @classmethod
    def _reject_blank_answer(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field 'answer' must not be empty or whitespace-only.")
        return stripped
