from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.conversation.conversation_service import ConversationAccessDeniedError
from app.conversation.state_machine import ConversationNotFoundError
from app.database.app_db import get_app_db
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from app.schemas.sql_models import (
    SQLExecuteRequest,
    SQLExecutionResult,
    SQLGenerateRequest,
    SQLGenerationResponse,
    SQLValidateRequest,
    SQLValidationResult,
)
from app.services.schema_extractor import SchemaExtractionError, SchemaNotFoundError
from app.sql.date_resolver import InvalidDateExpressionError
from app.sql.executor import (
    SecureSQLExecutor,
    SQLExecutionDatabaseError,
    SQLExecutionPermissionError,
    SQLExecutionTimeoutError,
    SQLExecutionValidationError,
)
from app.sql.generator_service import (
    EmptySQLQuestionError,
    SQLGenerationFailedError,
    SQLGeneratorService,
)

router = APIRouter(prefix="/api/sql", tags=["sql"])


def get_sql_generator_service() -> SQLGeneratorService:
    """FastAPI dependency returning a SQLGeneratorService instance."""
    return SQLGeneratorService()


def get_sql_executor() -> SecureSQLExecutor:
    """FastAPI dependency returning a SecureSQLExecutor instance."""
    return SecureSQLExecutor()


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


def _map_sql_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, (EmptySQLQuestionError, InvalidDateExpressionError)):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    if isinstance(exc, (ConversationNotFoundError, SchemaNotFoundError)):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    if isinstance(exc, ConversationAccessDeniedError):
        return HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        )
    if isinstance(exc, SchemaExtractionError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    if isinstance(exc, LLMRateLimitError):
        return HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        )
    if isinstance(exc, LLMTimeoutError):
        return HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        )
    if isinstance(exc, (LLMConfigurationError, LLMAuthenticationError)):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    if isinstance(exc, (SQLGenerationFailedError, LLMError)):
        return HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        )
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=str(exc),
    )


@router.post("/generate", response_model=SQLGenerationResponse)
def generate_sql(
    payload: SQLGenerateRequest,
    db: Session = Depends(get_app_db),
    user_id: uuid.UUID | None = Depends(get_optional_user_id),
    service: SQLGeneratorService = Depends(get_sql_generator_service),
) -> SQLGenerationResponse:
    """Generate a validated, read-only PostgreSQL SQL query without executing it."""
    try:
        return service.generate(
            question=payload.question,
            schema_name=payload.schema_name,
            conversation_id=payload.conversation_id,
            db=db if payload.conversation_id is not None else None,
            user_id=user_id,
        )
    except (
        EmptySQLQuestionError,
        InvalidDateExpressionError,
        ConversationNotFoundError,
        ConversationAccessDeniedError,
        SchemaNotFoundError,
        SchemaExtractionError,
        SQLGenerationFailedError,
        LLMError,
    ) as exc:
        raise _map_sql_exception(exc) from exc


@router.post("/validate", response_model=SQLValidationResult)
def validate_sql(
    payload: SQLValidateRequest,
    executor: SecureSQLExecutor = Depends(get_sql_executor),
) -> SQLValidationResult:
    """Validate a PostgreSQL SQL query using AST parsing and schema allowlists."""
    try:
        return executor.validate(
            sql=payload.sql,
            schema_name=payload.schema_name,
        )
    except (SchemaNotFoundError, SchemaExtractionError) as exc:
        raise _map_sql_exception(exc) from exc


@router.post("/execute", response_model=SQLExecutionResult)
def execute_sql(
    payload: SQLExecuteRequest,
    executor: SecureSQLExecutor = Depends(get_sql_executor),
) -> SQLExecutionResult:
    """Validate and execute a read-only PostgreSQL SQL query with strict safety limits."""
    try:
        return executor.execute(
            sql=payload.sql,
            parameters=payload.parameters,
            schema_name=payload.schema_name,
        )
    except SQLExecutionValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": "SQL validation failed.", "errors": exc.errors},
        ) from exc
    except SQLExecutionTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        ) from exc
    except SQLExecutionPermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except SQLExecutionDatabaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except (SchemaNotFoundError, SchemaExtractionError) as exc:
        raise _map_sql_exception(exc) from exc
