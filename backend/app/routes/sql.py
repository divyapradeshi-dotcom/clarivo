from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.ask.permissions import allowed_tables_for_role
from app.ask.schema_context import build_ask_schema
from app.auth import ClerkUser, get_current_user
from app.config import get_settings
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
from app.schemas.schema_models import DatabaseSchema
from app.schemas.sql_models import (
    SQLExecuteRequest,
    SQLExecutionResult,
    SQLGenerateRequest,
    SQLGenerationResponse,
    SQLValidateRequest,
    SQLValidationResult,
)
from app.services.schema_cache import schema_cache
from app.services.schema_extractor import SchemaExtractionError, SchemaNotFoundError
from app.sql.allowlist import AllowlistPolicy, SQLAllowlist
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

router = APIRouter(
    prefix="/api/sql",
    tags=["sql"],
    dependencies=[Depends(get_current_user)],
)


def _role_tables_or_403(role: str) -> list[str]:
    allowed_tables = allowed_tables_for_role(role)
    if not allowed_tables:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your role is not permitted to query any tables.",
        )
    return allowed_tables


def get_sql_generator_service(
    user: ClerkUser = Depends(get_current_user),
) -> SQLGeneratorService:
    """FastAPI dependency returning a role-scoped SQLGeneratorService instance."""
    allowed_tables = _role_tables_or_403(user.role)
    hidden_columns = list(get_settings().ASK_HIDDEN_COLUMNS)

    def _schema_provider(schema_name: str) -> DatabaseSchema:
        raw_schema = schema_cache.get_schema(schema_name=schema_name)
        return build_ask_schema(
            raw_schema,
            allowed_tables=allowed_tables,
            hidden_columns=hidden_columns,
        )

    return SQLGeneratorService(schema_provider=_schema_provider)


def get_sql_executor(user: ClerkUser = Depends(get_current_user)) -> SecureSQLExecutor:
    """FastAPI dependency returning a role-scoped SecureSQLExecutor instance."""
    allowed_tables = {
        table.strip().lower() for table in _role_tables_or_403(user.role)
    }
    settings = get_settings()
    allowed_schemas = frozenset(
        schema.strip().lower() for schema in settings.SQL_ALLOWED_SCHEMAS if schema.strip()
    ) or frozenset({"public"})

    def _allowlist_provider(schema_name: str) -> SQLAllowlist:
        normalized = schema_name.strip().lower()
        schema = schema_cache.get_schema(schema_name=normalized)
        policy = AllowlistPolicy(
            allowed_schemas=allowed_schemas,
            allowed_tables={normalized: frozenset(allowed_tables)},
        )
        return SQLAllowlist.from_database_schema(schema, policy=policy)

    return SecureSQLExecutor(allowlist_provider=_allowlist_provider)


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
    user: ClerkUser = Depends(get_current_user),
    service: SQLGeneratorService = Depends(get_sql_generator_service),
) -> SQLGenerationResponse:
    """Generate a validated, read-only PostgreSQL SQL query without executing it."""
    try:
        return service.generate(
            question=payload.question,
            schema_name=payload.schema_name,
            conversation_id=payload.conversation_id,
            db=db if payload.conversation_id is not None else None,
            user_id=user.user_id,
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
