from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError, OperationalError, ProgrammingError, SQLAlchemyError

from app.config import get_settings
from app.database.business_db import business_engine
from app.schemas.sql_models import SQLExecutionResult, SQLValidationResult
from app.sql.allowlist import AllowlistManager, SQLAllowlist, allowlist_manager
from app.sql.sqlglot_validator import SQLGlotValidator

logger = logging.getLogger(__name__)

_PARAM_NAME_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")
_RESERVED_PARAM = "_clarivo_max_rows"


class SQLExecutionError(Exception):
    """Base exception for secure SQL execution failures."""


class SQLExecutionValidationError(SQLExecutionError):
    """Raised when SQL fails validation prior to execution."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


class SQLExecutionTimeoutError(SQLExecutionError):
    """Raised when SQL execution exceeds the configured statement timeout."""


class SQLExecutionPermissionError(SQLExecutionError):
    """Raised when the read-only database role lacks permission or attempts a write."""


class SQLExecutionDatabaseError(SQLExecutionError):
    """Raised when a sanitized database error occurs during execution."""


def _extract_pgcode(exc: BaseException) -> str | None:
    orig = getattr(exc, "orig", None)
    if orig is not None:
        sqlstate = getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)
        if isinstance(sqlstate, str):
            return sqlstate
    return None


def _is_timeout_error(exc: BaseException) -> bool:
    pgcode = _extract_pgcode(exc)
    if pgcode == "57014":
        return True
    msg = str(getattr(exc, "orig", exc)).lower()
    return "statement timeout" in msg or "canceling statement" in msg or "query_canceled" in msg


def _is_permission_error(exc: BaseException) -> bool:
    pgcode = _extract_pgcode(exc)
    if pgcode in {"42501", "25006"}:
        return True
    msg = str(getattr(exc, "orig", exc)).lower()
    return (
        "permission denied" in msg
        or "read-only transaction" in msg
        or "cannot execute" in msg and "read-only" in msg
    )


class SecureSQLExecutor:
    """Executes validated read-only SQL inside a bounded, timed, read-only transaction."""

    def __init__(
        self,
        *,
        engine: Engine | None = None,
        allowlist_provider: Callable[[str], SQLAllowlist] | None = None,
        manager: AllowlistManager | None = None,
        timeout_seconds: float | None = None,
        max_rows: int | None = None,
    ) -> None:
        settings = get_settings()
        self._engine = engine or business_engine
        self._manager = manager or allowlist_manager
        self._allowlist_provider = allowlist_provider
        self._timeout_seconds = (
            float(timeout_seconds)
            if timeout_seconds is not None
            else settings.SQL_STATEMENT_TIMEOUT_SECONDS
        )
        self._max_rows = (
            int(max_rows)
            if max_rows is not None
            else settings.SQL_MAX_RESULT_ROWS
        )

    def _get_allowlist(self, schema_name: str, allowlist: SQLAllowlist | None) -> SQLAllowlist:
        if allowlist is not None:
            return allowlist
        if self._allowlist_provider is not None:
            return self._allowlist_provider(schema_name)
        return self._manager.get_allowlist(schema_name=schema_name)

    def validate(
        self,
        sql: str,
        *,
        schema_name: str = "public",
        allowlist: SQLAllowlist | None = None,
    ) -> SQLValidationResult:
        """Validate SQL against the active allowlist using SQLGlotValidator."""
        effective_allowlist = self._get_allowlist(schema_name=schema_name, allowlist=allowlist)
        validator = SQLGlotValidator(allowlist=effective_allowlist)
        return validator.validate(sql)

    def execute(
        self,
        sql: str,
        *,
        parameters: dict[str, Any] | None = None,
        schema_name: str = "public",
        allowlist: SQLAllowlist | None = None,
        timeout_seconds: float | None = None,
        max_rows: int | None = None,
    ) -> SQLExecutionResult:
        """
        Validate and execute a read-only SQL query using parameterized execution.

        Never executes SQL that fails AST + allowlist validation.
        """
        validation = self.validate(sql=sql, schema_name=schema_name, allowlist=allowlist)
        if not validation.is_valid or not validation.normalized_sql:
            raise SQLExecutionValidationError(
                validation.errors or ["SQL query failed security validation."]
            )

        bound_params = self._sanitize_parameters(parameters or {})
        effective_timeout = (
            float(timeout_seconds) if timeout_seconds is not None else self._timeout_seconds
        )
        effective_max_rows = int(max_rows) if max_rows is not None else self._max_rows
        if effective_timeout <= 0:
            raise ValueError("timeout_seconds must be greater than 0.")
        if effective_max_rows < 1:
            raise ValueError("max_rows must be at least 1.")

        bounded_sql = (
            f"SELECT * FROM ({validation.normalized_sql}) AS _clarivo_bounded "
            f"LIMIT :{_RESERVED_PARAM}"
        )
        exec_params = {**bound_params, _RESERVED_PARAM: effective_max_rows + 1}

        start_time = time.perf_counter()
        conn = None
        trans = None
        try:
            conn = self._engine.connect()
            trans = conn.begin()
            dialect = self._engine.dialect.name

            if dialect == "postgresql":
                conn.execute(text("SET TRANSACTION READ ONLY"))
                timeout_ms = max(1, int(round(effective_timeout * 1000)))
                conn.execute(text(f"SET LOCAL statement_timeout = {timeout_ms}"))
            elif dialect == "sqlite":
                conn.execute(text("PRAGMA query_only = ON"))

            result = conn.execute(text(bounded_sql), exec_params)
            columns = list(result.keys())
            fetched = result.fetchmany(effective_max_rows + 1)

            truncated = len(fetched) > effective_max_rows
            if truncated:
                fetched = fetched[:effective_max_rows]

            rows = [dict(zip(columns, row)) for row in fetched]
            elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)

            return SQLExecutionResult(
                columns=columns,
                rows=rows,
                row_count=len(rows),
                execution_time_ms=elapsed_ms,
                truncated=truncated,
                normalized_sql=validation.normalized_sql,
            )
        except (OperationalError, ProgrammingError, DBAPIError) as exc:
            if trans is not None:
                try:
                    trans.rollback()
                except Exception:
                    pass
            if _is_timeout_error(exc):
                logger.warning("SQL execution timed out after %.2fs", effective_timeout)
                raise SQLExecutionTimeoutError(
                    "Query execution timed out and was cancelled."
                ) from None
            if _is_permission_error(exc):
                logger.warning("SQL execution rejected by database permissions")
                raise SQLExecutionPermissionError(
                    "Query execution was denied by read-only database permissions."
                ) from None
            logger.warning("SQL execution failed with database error (code=%s)", _extract_pgcode(exc))
            raise SQLExecutionDatabaseError(
                "Database query execution failed safely without modifying data."
            ) from None
        except SQLAlchemyError as exc:
            if trans is not None:
                try:
                    trans.rollback()
                except Exception:
                    pass
            logger.warning("SQL execution failed with SQLAlchemy error (%s)", type(exc).__name__)
            raise SQLExecutionDatabaseError(
                "Database query execution failed safely without modifying data."
            ) from None
        finally:
            if trans is not None and trans.is_active:
                try:
                    trans.rollback()
                except Exception:
                    pass
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass

    @staticmethod
    def _sanitize_parameters(parameters: dict[str, Any]) -> dict[str, Any]:
        sanitized: dict[str, Any] = {}
        for key, value in parameters.items():
            if not isinstance(key, str) or not _PARAM_NAME_RE.match(key):
                raise SQLExecutionValidationError(
                    [f"Invalid query parameter name '{key}'."]
                )
            if key == _RESERVED_PARAM:
                raise SQLExecutionValidationError(
                    [f"Parameter name '{_RESERVED_PARAM}' is reserved."]
                )
            sanitized[key] = value
        return sanitized

