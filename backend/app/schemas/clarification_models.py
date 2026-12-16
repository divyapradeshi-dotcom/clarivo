from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ClarificationStatus = Literal["clear", "needs_clarification", "unsupported"]

AmbiguityCategory = Literal[
    "missing_metric",
    "missing_time_period",
    "ambiguous_term",
    "missing_grouping",
    "unclear_ranking",
    "multiple_columns",
    "missing_filter",
    "ambiguous_reference",
    "unsupported_request",
]


class SemanticMapping(BaseModel):
    """Mapping between a user/business term and actual schema tables/columns."""

    model_config = ConfigDict(extra="forbid")

    term: str = Field(..., min_length=1)
    mapped_tables: list[str] = Field(default_factory=list)
    mapped_columns: list[str] = Field(default_factory=list)
    confidence: Literal["known", "inferred", "ambiguous"] = "known"
    description: str | None = None


class BusinessDefinition(BaseModel):
    """Optional explicit business rule or metric definition."""

    model_config = ConfigDict(extra="forbid")

    term: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    target_table: str | None = None
    target_column: str | None = None
    aggregation: str | None = None
    default_time_column: str | None = None
    default_time_period: str | None = None


class BusinessDefinitionsConfig(BaseModel):
    """Optional collection of explicit business definitions and rules."""

    model_config = ConfigDict(extra="forbid")

    definitions: dict[str, BusinessDefinition] = Field(default_factory=dict)
    default_time_rule: str | None = None


class SemanticContext(BaseModel):
    """Schema-grounded semantic context built for a user question."""

    model_config = ConfigDict(extra="forbid")

    schema_name: str
    available_tables: list[str] = Field(default_factory=list)
    table_summaries: dict[str, list[str]] = Field(default_factory=dict)
    relationships: list[str] = Field(default_factory=list)
    known_mappings: list[SemanticMapping] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    ambiguous_terms: list[str] = Field(default_factory=list)
    missing_elements: list[AmbiguityCategory] = Field(default_factory=list)
    unsupported_reasons: list[str] = Field(default_factory=list)


class ClarificationQuestion(BaseModel):
    """A single targeted clarification question with schema-grounded options."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1)
    question: str = Field(..., min_length=1)
    options: list[str] = Field(default_factory=list)
    default: str | None = None
    allow_custom_input: bool = True
    category: AmbiguityCategory | None = None

    @field_validator("id", "question")
    @classmethod
    def _reject_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be empty or whitespace-only.")
        return stripped


class ClarificationAnswer(BaseModel):
    """User's answer to a single clarification question."""

    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(..., min_length=1)
    selected_option: str | None = None
    custom_input: str | None = None

    @field_validator("question_id")
    @classmethod
    def _reject_blank_id(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("question_id must not be empty or whitespace-only.")
        return stripped

    @model_validator(mode="after")
    def _validate_has_answer(self) -> "ClarificationAnswer":
        selected = self.selected_option.strip() if isinstance(self.selected_option, str) else None
        custom = self.custom_input.strip() if isinstance(self.custom_input, str) else None
        if not selected and not custom:
            raise ValueError(
                f"Answer for '{self.question_id}' must provide selected_option or custom_input."
            )
        self.selected_option = selected or None
        self.custom_input = custom or None
        return self

    @property
    def resolved_value(self) -> str:
        """Return the effective answer text, preferring custom_input if provided."""
        if self.custom_input:
            return self.custom_input
        assert self.selected_option is not None
        return self.selected_option


class ClarificationContext(BaseModel):
    """Isolated per-session clarification state."""

    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(..., min_length=1)
    original_question: str = Field(..., min_length=1)
    schema_name: str = "public"
    asked_questions: list[ClarificationQuestion] = Field(default_factory=list)
    answered_questions: dict[str, str] = Field(default_factory=dict)
    semantic_mappings: list[SemanticMapping] = Field(default_factory=list)
    turn_count: int = 0


class LLMSemanticAssessment(BaseModel):
    """Structured LLM output for semantic & ambiguity assessment."""

    model_config = ConfigDict(extra="forbid")

    is_supported: bool = True
    unsupported_reason: str | None = None
    detected_mappings: list[SemanticMapping] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    ambiguous_terms: list[str] = Field(default_factory=list)
    missing_elements: list[AmbiguityCategory] = Field(default_factory=list)
    candidate_questions: list[ClarificationQuestion] = Field(default_factory=list)
    explanation: str = Field(..., min_length=1)


class LLMRewriteOutput(BaseModel):
    """Structured LLM output for rewriting a question with clarification answers."""

    model_config = ConfigDict(extra="forbid")

    rewritten_question: str = Field(..., min_length=1)
    resolved_metrics: list[str] = Field(default_factory=list)
    filters: list[str] = Field(default_factory=list)
    grouping: list[str] = Field(default_factory=list)
    time_range: str | None = None
    remaining_ambiguities: list[str] = Field(default_factory=list)


class ClarificationAnalyzeRequest(BaseModel):
    """API request payload for POST /api/clarification/analyze."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(..., min_length=1)
    schema_name: str = Field(default="public", min_length=1)
    session_id: str | None = None
    business_definitions: dict[str, BusinessDefinition] | None = None

    @field_validator("question", "schema_name")
    @classmethod
    def _reject_blank_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be empty or whitespace-only.")
        return stripped


class ClarificationAnalyzeResponse(BaseModel):
    """API response payload for POST /api/clarification/analyze."""

    model_config = ConfigDict(extra="forbid")

    status: ClarificationStatus
    needs_clarification: bool
    session_id: str
    rewritten_question: str | None = None
    questions: list[ClarificationQuestion] = Field(default_factory=list)
    semantic_mappings: list[SemanticMapping] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    unsupported_reason: str | None = None
    context: ClarificationContext | None = None
    intent: str | None = None


class ClarificationResolveRequest(BaseModel):
    """API request payload for POST /api/clarification/resolve."""

    model_config = ConfigDict(extra="forbid")

    original_question: str | None = None
    session_id: str | None = None
    context: ClarificationContext | None = None
    answers: list[ClarificationAnswer] = Field(..., min_length=1)

    @field_validator("answers", mode="before")
    @classmethod
    def _normalize_answers(cls, value: Any) -> Any:
        if isinstance(value, dict):
            return [
                {"question_id": str(k), "selected_option": str(v)}
                for k, v in value.items()
            ]
        return value

    @model_validator(mode="after")
    def _validate_session_or_context(self) -> "ClarificationResolveRequest":
        if self.original_question is not None:
            stripped = self.original_question.strip()
            if not stripped:
                raise ValueError("original_question must not be empty or whitespace-only.")
            self.original_question = stripped
        if not self.session_id and not self.context and not self.original_question:
            raise ValueError(
                "Either session_id, context, or original_question must be provided."
            )
        return self


class ClarificationResolveResponse(BaseModel):
    """API response payload for POST /api/clarification/resolve."""

    model_config = ConfigDict(extra="forbid")

    status: ClarificationStatus
    needs_clarification: bool
    session_id: str
    rewritten_question: str | None = None
    resolved_metrics: list[str] = Field(default_factory=list)
    filters: list[str] = Field(default_factory=list)
    grouping: list[str] = Field(default_factory=list)
    time_range: str | None = None
    resolved_mappings: list[SemanticMapping] = Field(default_factory=list)
    remaining_ambiguities: list[str] = Field(default_factory=list)
    questions: list[ClarificationQuestion] = Field(default_factory=list)
    context: ClarificationContext | None = None
