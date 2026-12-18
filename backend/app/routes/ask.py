from __future__ import annotations

import math
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.ask.history import AskHistoryStore
from app.ask.rate_limit import InMemoryRateLimiter, RateLimitExceededError
from app.ask.service import (
    AskEmptyQuestionError,
    AskGenerationError,
    AskPermissionError,
    AskService,
)
from app.auth import ClerkUser, get_current_user
from app.config import get_settings
from app.database.app_db import get_app_db
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from app.schemas.ask_models import AskRequest, AskResponse
from app.services.schema_extractor import SchemaExtractionError, SchemaNotFoundError
from app.sql.executor import (
    SQLExecutionDatabaseError,
    SQLExecutionPermissionError,
    SQLExecutionTimeoutError,
    SQLExecutionValidationError,
)

router = APIRouter(prefix="/api", tags=["ask"])

_rate_limiter_lock = Lock()
_rate_limiter: InMemoryRateLimiter | None = None


def require_ask_user(user: ClerkUser = Depends(get_current_user)) -> ClerkUser:
    """Require a verified Clerk user whose role is permitted to use Ask AI."""
    settings = get_settings()
    allowed_roles = {
        role.strip().lower(): role.strip() for role in settings.ASK_ALLOWED_ROLES if role.strip()
    }
    canonical_role = allowed_roles.get(user.role.strip().lower())
    if canonical_role is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your role is not permitted to use Ask AI.",
        )
    return ClerkUser(
        user_id=user.user_id,
        clerk_user_id=user.clerk_user_id,
        role=canonical_role,
        session_id=user.session_id,
    )


def get_ask_rate_limiter() -> InMemoryRateLimiter:
    """Return the shared Ask AI rate limiter instance."""
    global _rate_limiter
    with _rate_limiter_lock:
        if _rate_limiter is None:
            settings = get_settings()
            _rate_limiter = InMemoryRateLimiter(
                max_requests=settings.ASK_RATE_LIMIT_MAX_REQUESTS,
                window_seconds=settings.ASK_RATE_LIMIT_WINDOW_SECONDS,
            )
        return _rate_limiter


def get_ask_service(db: Session = Depends(get_app_db)) -> AskService:
    """FastAPI dependency returning a configured AskService instance."""
    return AskService(
        rate_limiter=get_ask_rate_limiter(),
        history_store=AskHistoryStore(db),
    )


def _map_ask_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, RateLimitExceededError):
        retry_after = max(1, int(math.ceil(exc.retry_after_seconds)))
        return HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many questions right now. Please wait a moment and try again.",
            headers={"Retry-After": str(retry_after)},
        )
    if isinstance(exc, AskEmptyQuestionError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Enter a question to ask the assistant.",
        )
    if isinstance(exc, AskPermissionError):
        return HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your role is not permitted to query that data.",
        )
    if isinstance(exc, AskGenerationError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="I could not find that in your data. Try rephrasing.",
        )
    if isinstance(exc, (LLMTimeoutError, SQLExecutionTimeoutError)):
        return HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The question took too long to answer. Please try rephrasing it or ask something simpler.",
        )
    if isinstance(exc, LLMRateLimitError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI assistant is busy right now. Please wait a moment and try again.",
        )
    if isinstance(exc, (LLMConfigurationError, LLMAuthenticationError)):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI assistant is not available right now. Please try again later.",
        )
    if isinstance(exc, (SQLExecutionValidationError,)):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="I could not find that in your data. Try rephrasing.",
        )
    if isinstance(exc, SQLExecutionPermissionError):
        return HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="That query is not permitted.",
        )
    if isinstance(exc, SQLExecutionDatabaseError):
        return HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The query could not be completed. Try rephrasing your question.",
        )
    if isinstance(exc, SchemaNotFoundError):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The database schema could not be found.",
        )
    if isinstance(exc, SchemaExtractionError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The database is currently unavailable. Please try again later.",
        )
    if isinstance(exc, LLMError):
        return HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI assistant is temporarily unavailable. Please try again in a moment.",
        )
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Something went wrong while answering your question. Please try again.",
    )


@router.post("/ask", response_model=AskResponse)
def ask_question(
    payload: AskRequest,
    user: ClerkUser = Depends(require_ask_user),
    service: AskService = Depends(get_ask_service),
) -> AskResponse:
    """Answer a data question using the read-only database and a grounded LLM workflow."""
    try:
        return service.answer(
            question=payload.question,
            conversation_id=payload.conversation_id,
            user_id=user.user_id,
            role=user.role,
            clarification_answers=payload.clarification_answers,
            history=payload.history,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise _map_ask_exception(exc) from exc
