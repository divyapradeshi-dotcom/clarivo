from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.clarification_models import (
    ClarificationAnswer,
    ClarificationQuestion,
)
from app.schemas.result_models import FormattedResult, VisualizationConfig


class ConversationState(str, Enum):
    """Deterministic conversation lifecycle states."""

    NEW = "NEW"
    ANALYZING = "ANALYZING"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
    READY = "READY"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    ERROR = "ERROR"


MessageRole = Literal["user", "assistant"]
MessageType = Literal["normal", "clarification", "clarification_answer", "system"]
SlotSource = Literal["user_input", "clarification_answer", "explicit_business_rule"]
ClarificationRecordStatus = Literal["pending", "answered"]

FollowUpType = Literal[
    "continuation",
    "modification",
    "additional_filter",
    "sorting_change",
    "limit_change",
    "new_unrelated_question",
    "clarification_answer",
    "reset",
    "initial_request",
]


class SlotData(BaseModel):
    """Structured representation of a resolved conversation slot."""

    model_config = ConfigDict(extra="forbid")

    slot_name: str = Field(..., min_length=1, max_length=64)
    slot_value: Any
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    source: SlotSource = "user_input"
    is_confirmed: bool = False
    updated_at: datetime | None = None


class ClarificationRecordOut(BaseModel):
    """API representation of a clarification history entry."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    question_id: str
    question_text: str
    options: list[Any] = Field(default_factory=list)
    selected_answer: Any = None
    status: ClarificationRecordStatus
    created_at: datetime
    answered_at: datetime | None = None


class MessageOut(BaseModel):
    """API representation of a persisted conversation message."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: MessageRole
    content: str
    message_type: MessageType
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class ConversationCreateRequest(BaseModel):
    """Request payload for POST /api/conversations."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=255)
    user_id: uuid.UUID | None = None
    schema_name: str = Field(default="public", min_length=1)

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("schema_name")
    @classmethod
    def _reject_blank_schema(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("schema_name must not be empty or whitespace-only.")
        return stripped


class ConversationCreateResponse(BaseModel):
    """Response payload for POST /api/conversations."""

    model_config = ConfigDict(extra="forbid")

    conversation_id: uuid.UUID
    user_id: uuid.UUID | None = None
    title: str | None = None
    state: ConversationState
    created_at: datetime
    updated_at: datetime


class ConversationMessageRequest(BaseModel):
    """Request payload for POST /api/conversations/{conversation_id}/messages."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(..., min_length=1)
    schema_name: str = Field(default="public", min_length=1)
    request_id: uuid.UUID | None = None
    start_new_request: bool = False

    @field_validator("message", "schema_name")
    @classmethod
    def _reject_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be empty or whitespace-only.")
        return stripped


MessageResponseType = Literal["clarification", "result", "error"]


class ConversationMessageResponse(BaseModel):
    """Response payload for POST /api/conversations/{conversation_id}/messages."""

    model_config = ConfigDict(extra="forbid")

    type: MessageResponseType = "result"
    conversation_id: uuid.UUID
    assistant_response: str
    state: ConversationState
    resolved_slots: dict[str, SlotData] = Field(default_factory=dict)
    pending_clarification: list[ClarificationQuestion] | None = None
    follow_up_type: FollowUpType | None = None
    effective_question: str | None = None
    intent: str | None = None
    request_id: uuid.UUID | None = None
    sql: str | None = None
    result: FormattedResult | None = None
    chart: VisualizationConfig | None = None
    summary: str | None = None
    assumptions: list[str] = Field(default_factory=list)
    error: str | None = None


class ConversationStateResponse(BaseModel):
    """Response payload for GET /api/conversations/{conversation_id}/state."""

    model_config = ConfigDict(extra="forbid")

    conversation_id: uuid.UUID
    state: ConversationState
    pending_clarification: list[ClarificationQuestion] | None = None
    active_request_id: uuid.UUID | None = None
    resolved_slots: dict[str, SlotData] = Field(default_factory=dict)
    updated_at: datetime


class ConversationHistoryResponse(BaseModel):
    """Response payload for GET /api/conversations/{conversation_id}."""

    model_config = ConfigDict(extra="forbid")

    conversation_id: uuid.UUID
    user_id: uuid.UUID | None = None
    title: str | None = None
    state: ConversationState
    messages: list[MessageOut] = Field(default_factory=list)
    resolved_slots: dict[str, SlotData] = Field(default_factory=dict)
    pending_clarification: list[ClarificationQuestion] | None = None
    clarification_history: list[ClarificationRecordOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ConversationClarificationResolveRequest(BaseModel):
    """Request payload for POST /api/conversations/{conversation_id}/clarifications/resolve."""

    model_config = ConfigDict(extra="forbid")

    answers: list[ClarificationAnswer] = Field(..., min_length=1)
    schema_name: str = Field(default="public", min_length=1)
    request_id: uuid.UUID | None = None

    @field_validator("schema_name")
    @classmethod
    def _reject_blank_schema(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("schema_name must not be empty or whitespace-only.")
        return stripped


class ConversationNewRequestPayload(BaseModel):
    """Request payload for POST /api/conversations/{conversation_id}/new-request."""

    model_config = ConfigDict(extra="forbid")

    message: str | None = None
    schema_name: str = Field(default="public", min_length=1)
    request_id: uuid.UUID | None = None


class FollowUpAnalysisOutput(BaseModel):
    """Structured LLM/semantic output for follow-up classification & slot extraction."""

    model_config = ConfigDict(extra="forbid")

    follow_up_type: FollowUpType
    is_new_unrelated_request: bool = False
    extracted_slots: dict[str, Any] = Field(default_factory=dict)
    cleared_slots: list[str] = Field(default_factory=list)
    rewritten_standalone_question: str = Field(..., min_length=1)
    explanation: str = Field(..., min_length=1)
