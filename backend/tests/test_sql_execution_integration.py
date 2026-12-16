from __future__ import annotations

import pytest
from sqlalchemy import text

from app.database.business_db import business_engine
from app.services.schema_cache import schema_cache
from app.sql.allowlist import allowlist_manager
from app.sql.executor import (
    SecureSQLExecutor,
    SQLExecutionPermissionError,
    SQLExecutionTimeoutError,
    SQLExecutionValidationError,
)


@pytest.mark.integration
def test_postgres_allowlist_and_select_execution() -> None:
    """Validate and execute a real SELECT query against the actual PostgreSQL schema."""
    entry = schema_cache.refresh("public")
    schema = entry.schema
    assert len(schema.tables) > 0

    first_table = schema.tables[0]
    first_col = first_table.columns[0].name

    allowlist = allowlist_manager.refresh("public")
    assert allowlist.is_table_allowed(first_table.table_name)
    assert allowlist.is_schema_allowed("app") is False

    executor = SecureSQLExecutor(max_rows=5)
    result = executor.execute(
        f"SELECT {first_col} FROM {first_table.table_name}",
        schema_name="public",
    )
    assert result.columns == [first_col]
    assert result.row_count <= 5
    assert result.execution_time_ms >= 0.0


@pytest.mark.integration
def test_postgres_blocks_app_schema_and_writes() -> None:
    """Ensure validator blocks app schema and executor enforces read-only transaction."""
    executor = SecureSQLExecutor()

    with pytest.raises(SQLExecutionValidationError):
        executor.execute("SELECT id FROM app.conversations")

    # Even if we bypass validator directly at DB level with business_engine,
    # PostgreSQL role + READ ONLY transaction must reject writes.
    with business_engine.connect() as conn:
        trans = conn.begin()
        try:
            conn.execute(text("SET TRANSACTION READ ONLY"))
            with pytest.raises(Exception):
                conn.execute(text("CREATE TABLE public._should_fail_ro (id INT)"))
        finally:
            trans.rollback()


@pytest.mark.integration
def test_postgres_timeout_enforced_when_bypassing_func_check() -> None:
    """Verify PostgreSQL statement_timeout cancels long-running queries."""
    # Direct connection test to verify statement_timeout behavior in PostgreSQL
    with business_engine.connect() as conn:
        trans = conn.begin()
        try:
            conn.execute(text("SET TRANSACTION READ ONLY"))
            conn.execute(text("SET LOCAL statement_timeout = 50"))
            with pytest.raises(Exception) as exc_info:
                conn.execute(text("SELECT pg_sleep(1)"))
            assert "timeout" in str(exc_info.value).lower() or "cancel" in str(exc_info.value).lower()
        finally:
            trans.rollback()
