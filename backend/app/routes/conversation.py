from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.conversation.conversation_service import (
    ConversationAccessDeniedError,
    ConversationService,
    EmptyConversationMessageError,
)
from app.conversation.state_machine import (
    ConcurrentRequestError,
    ConversationNotFoundError,
    InvalidStateTransitionError,
)
from app.database.app_db import get_app_db
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from app.schemas.conversation_models import (
    ConversationClarificationResolveRequest,
    ConversationCreateRequest,
    ConversationCreateResponse,
    ConversationHistoryResponse,
    ConversationMessageRequest,
    ConversationMessageResponse,
    ConversationNewRequestPayload,
    ConversationStateResponse,
)
from app.services.schema_extractor import SchemaExtractionError, SchemaNotFoundError

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


def get_conversation_service() -> ConversationService:
    """FastAPI dependency returning a ConversationService instance."""
    return ConversationService(execute_pipeline=True)


def get_optional_user_id(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
) -> uuid.UUID | None:
    """Parse optional X-User-Id header as UUID when provided."""
    if x_user_id is None or not x_user_id.strip():
        return None
    try:
        return uuid.UUID(x_user_id.strip())
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="X-User-Id header must be a valid UUID.",
        ) from exc


def _map_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, ConversationNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, ConversationAccessDeniedError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, (ConcurrentRequestError, InvalidStateTransitionError)):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, EmptyConversationMessageError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    if isinstance(exc, SchemaNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, SchemaExtractionError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    if isinstance(exc, LLMRateLimitError):
        return HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc))
    if isinstance(exc, LLMTimeoutError):
        return HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc))
    if isinstance(exc, (LLMConfigurationError, LLMAuthenticationError)):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    return HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))


@router.post("", response_model=ConversationCreateResponse, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreateRequest | None = None,
    db: Session = Depends(get_app_db),
    header_user_id: uuid.UUID | None = Depends(get_optional_user_id),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationCreateResponse:
    """Create a new persistent conversation."""
    body = payload or ConversationCreateRequest()
    effective_user_id = header_user_id or body.user_id
    return service.create_conversation(
        db,
        user_id=effective_user_id,
        title=body.title,
    )


@router.post("/{conversation_id}/messages", response_model=ConversationMessageResponse)
def send_message(
    conversation_id: uuid.UUID,
    payload: ConversationMessageRequest,
    db: Session = Depends(get_app_db),
    user_id: uuid.UUID | None = Depends(get_optional_user_id),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationMessageResponse:
    """Send a user message or follow-up within an existing conversation."""
    try:
        return service.send_message(
            db,
            conversation_id,
            message=payload.message,
            user_id=user_id,
            schema_name=payload.schema_name,
            request_id=payload.request_id,
            start_new_request=payload.start_new_request,
        )
    except (
        ConversationNotFoundError,
        ConversationAccessDeniedError,
        ConcurrentRequestError,
        InvalidStateTransitionError,
        EmptyConversationMessageError,
        SchemaNotFoundError,
        SchemaExtractionError,
        LLMError,
    ) as exc:
        raise _map_exception(exc) from exc


@router.get("/{conversation_id}", response_model=ConversationHistoryResponse)
def get_conversation_history(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_app_db),
    user_id: uuid.UUID | None = Depends(get_optional_user_id),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationHistoryResponse:
    """Retrieve full conversation history, resolved slots, and current state."""
    try:
        return service.get_conversation_history(db, conversation_id, user_id=user_id)
    except (ConversationNotFoundError, ConversationAccessDeniedError) as exc:
        raise _map_exception(exc) from exc


@router.get("/{conversation_id}/state", response_model=ConversationStateResponse)
def get_conversation_state(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_app_db),
    user_id: uuid.UUID | None = Depends(get_optional_user_id),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationStateResponse:
    """Retrieve current conversation state and resolved slots."""
    try:
        return service.get_conversation_state(db, conversation_id, user_id=user_id)
    except (ConversationNotFoundError, ConversationAccessDeniedError) as exc:
        raise _map_exception(exc) from exc


@router.post(
    "/{conversation_id}/clarifications/resolve",
    response_model=ConversationMessageResponse,
)
def resolve_clarifications(
    conversation_id: uuid.UUID,
    payload: ConversationClarificationResolveRequest,
    db: Session = Depends(get_app_db),
    user_id: uuid.UUID | None = Depends(get_optional_user_id),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationMessageResponse:
    """Accept clarification answers, update resolved slots, and resume analysis."""
    try:
        return service.resolve_clarifications(
            db,
            conversation_id,
            answers=payload.answers,
            user_id=user_id,
            schema_name=payload.schema_name,
            request_id=payload.request_id,
        )
    except (
        ConversationNotFoundError,
        ConversationAccessDeniedError,
        ConcurrentRequestError,
        InvalidStateTransitionError,
        SchemaNotFoundError,
        SchemaExtractionError,
        LLMError,
    ) as exc:
        raise _map_exception(exc) from exc


@router.post(
    "/{conversation_id}/new-request",
    response_model=ConversationMessageResponse | ConversationStateResponse,
)
def start_new_request(
    conversation_id: uuid.UUID,
    payload: ConversationNewRequestPayload | None = None,
    db: Session = Depends(get_app_db),
    user_id: uuid.UUID | None = Depends(get_optional_user_id),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationMessageResponse | ConversationStateResponse:
    """Start an unrelated new request in an existing conversation without inheriting prior slots."""
    body = payload or ConversationNewRequestPayload()
    try:
        return service.start_new_request(
            db,
            conversation_id,
            user_id=user_id,
            message=body.message,
            schema_name=body.schema_name,
            request_id=body.request_id,
        )
    except (
        ConversationNotFoundError,
        ConversationAccessDeniedError,
        ConcurrentRequestError,
        InvalidStateTransitionError,
        EmptyConversationMessageError,
        SchemaNotFoundError,
        SchemaExtractionError,
        LLMError,
    ) as exc:
        raise _map_exception(exc) from exc
