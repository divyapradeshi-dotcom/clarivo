from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.pool import StaticPool

from app.config import Settings
from app.main import app
from app.routes.sql import execute_sql, validate_sql
from app.schemas.schema_models import ColumnInfo, DatabaseSchema, TableInfo
from app.schemas.sql_models import SQLExecuteRequest, SQLValidateRequest
from app.services.schema_cache import SchemaCache
from app.sql.allowlist import AllowlistManager, AllowlistPolicy, SQLAllowlist
from app.sql.executor import (
    SecureSQLExecutor,
    SQLExecutionDatabaseError,
    SQLExecutionPermissionError,
    SQLExecutionTimeoutError,
    SQLExecutionValidationError,
)
from app.sql.sqlglot_validator import SQLGlotValidator


def _build_test_schema(schema_name: str = "public") -> DatabaseSchema:
    return DatabaseSchema(
        database="clarivo",
        schema_name=schema_name,
        extracted_at=datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc),
        tables=[
            TableInfo(
                schema_name=schema_name,
                table_name="merchants",
                columns=[
                    ColumnInfo(name="merchant_id", data_type="integer", is_nullable=False),
                    ColumnInfo(name="merchant_name", data_type="text", is_nullable=False),
                    ColumnInfo(name="category", data_type="text", is_nullable=True),
                    ColumnInfo(name="internal_secret", data_type="text", is_nullable=True),
                ],
            ),
            TableInfo(
                schema_name=schema_name,
                table_name="transactions",
                columns=[
                    ColumnInfo(name="txn_id", data_type="integer", is_nullable=False),
                    ColumnInfo(name="merchant_id", data_type="integer", is_nullable=False),
                    ColumnInfo(name="amount", data_type="numeric", is_nullable=False),
                    ColumnInfo(name="settled_at", data_type="timestamp", is_nullable=True),
                ],
            ),
            TableInfo(
                schema_name=schema_name,
                table_name="audit_logs",
                columns=[
                    ColumnInfo(name="log_id", data_type="integer", is_nullable=False),
                    ColumnInfo(name="event", data_type="text", is_nullable=False),
                ],
            ),
        ],
        relationships=[],
    )


def _build_allowlist(
    *,
    denied_tables: dict[str, frozenset[str]] | None = None,
    denied_columns: dict[str, dict[str, frozenset[str]]] | None = None,
) -> SQLAllowlist:
    schema = _build_test_schema("public")
    policy = AllowlistPolicy(
        allowed_schemas=frozenset({"public"}),
        denied_tables=denied_tables or {"public": frozenset({"audit_logs"})},
        denied_columns=denied_columns
        or {"public": {"merchants": frozenset({"internal_secret"})}},
    )
    return SQLAllowlist.from_database_schema(schema, policy=policy)


# ---------------------------------------------------------------------------
# Configuration Tests
# ---------------------------------------------------------------------------


def test_phase9_settings_defaults_and_validation() -> None:
    s = Settings(
        APP_READONLY_PASSWORD="ro_pw",
        APP_USER_PASSWORD="rw_pw",
        SQL_ALLOWED_SCHEMAS="public, analytics",
    )
    assert s.SQL_STATEMENT_TIMEOUT_SECONDS == 10.0
    assert s.SQL_MAX_RESULT_ROWS == 1000
    assert s.SQL_ALLOWED_SCHEMAS == ["public", "analytics"]
    assert s.SQL_VALIDATION_ENABLED is True

    with pytest.raises(ValidationError):
        Settings(
            APP_READONLY_PASSWORD="ro_pw",
            APP_USER_PASSWORD="rw_pw",
            SQL_ALLOWED_SCHEMAS="public,app",
        )

    with pytest.raises(ValidationError):
        Settings(
            APP_READONLY_PASSWORD="ro_pw",
            APP_USER_PASSWORD="rw_pw",
            SQL_STATEMENT_TIMEOUT_SECONDS=0,
        )

    with pytest.raises(ValidationError):
        Settings(
            APP_READONLY_PASSWORD="ro_pw",
            APP_USER_PASSWORD="rw_pw",
            SQL_MAX_RESULT_ROWS=0,
        )


# ---------------------------------------------------------------------------
# Allowlist Tests
# ---------------------------------------------------------------------------


def test_allowlist_schema_table_column_and_internal_exclusion() -> None:
    public_schema = _build_test_schema("public")
    app_schema = DatabaseSchema(
        database="clarivo",
        schema_name="app",
        extracted_at=datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc),
        tables=[
            TableInfo(
                schema_name="app",
                table_name="conversations",
                columns=[ColumnInfo(name="id", data_type="uuid", is_nullable=False)],
            )
        ],
        relationships=[],
    )
    policy = AllowlistPolicy(
        allowed_schemas=frozenset({"public", "app"}),
        denied_tables={"public": frozenset({"audit_logs"})},
        denied_columns={"public": {"merchants": frozenset({"internal_secret"})}},
    )
    allowlist = SQLAllowlist.from_database_schemas([public_schema, app_schema], policy=policy)

    assert allowlist.is_schema_allowed("public") is True
    assert allowlist.is_schema_allowed("app") is False
    assert allowlist.is_schema_allowed("pg_catalog") is False
    assert allowlist.is_schema_allowed("information_schema") is False

    assert allowlist.is_table_allowed("merchants") is True
    assert allowlist.is_table_allowed("audit_logs") is False
    assert allowlist.is_table_allowed("conversations", schema_name="app") is False

    assert allowlist.is_column_allowed("merchants", "merchant_name") is True
    assert allowlist.is_column_allowed("merchants", "internal_secret") is False


def test_allowlist_manager_refresh_picks_up_schema_changes() -> None:
    v1 = _build_test_schema("public")
    v2 = _build_test_schema("public")
    v2.tables.append(
        TableInfo(
            schema_name="public",
            table_name="refunds",
            columns=[ColumnInfo(name="refund_id", data_type="integer", is_nullable=False)],
        )
    )

    mock_cache = MagicMock(spec=SchemaCache)
    mock_cache.get_schema.return_value = v1
    mock_cache.refresh.return_value = MagicMock(schema=v2)

    manager = AllowlistManager(
        cache=mock_cache,
        policy=AllowlistPolicy(allowed_schemas=frozenset({"public"})),
    )
    al1 = manager.get_allowlist("public")
    assert al1.is_table_allowed("refunds") is False

    al2 = manager.refresh("public")
    assert al2.is_table_allowed("refunds") is True


# ---------------------------------------------------------------------------
# 9.4 Security Attack Tests (1–17: Validator & Allowlist)
# ---------------------------------------------------------------------------


def test_attack_01_select_query_allowed() -> None:
    validator = SQLGlotValidator(_build_allowlist())
    sql = """
        SELECT m.merchant_name, SUM(t.amount) AS total_amount
        FROM merchants m
        JOIN transactions t ON t.merchant_id = m.merchant_id
        WHERE t.settled_at >= :start_date
        GROUP BY m.merchant_name
        ORDER BY total_amount DESC
    """
    res = validator.validate(sql)
    assert res.is_valid is True
    assert res.errors == []
    assert res.normalized_sql is not None
    assert set(res.tables_used) == {"merchants", "transactions"}
    assert "merchants.merchant_name" in res.columns_used
    assert "transactions.amount" in res.columns_used


@pytest.mark.parametrize(
    ("attack_name", "sql"),
    [
        ("02_insert", "INSERT INTO merchants (merchant_id, merchant_name) VALUES (1, 'x')"),
        ("03_update", "UPDATE merchants SET merchant_name = 'hacked' WHERE merchant_id = 1"),
        ("04_delete", "DELETE FROM merchants WHERE merchant_id = 1"),
        ("05_drop_table", "DROP TABLE merchants"),
        ("06_alter_table", "ALTER TABLE merchants ADD COLUMN evil TEXT"),
        ("07_truncate", "TRUNCATE TABLE transactions"),
        (
            "08_multiple_statements",
            "SELECT merchant_id FROM merchants; DELETE FROM merchants;",
        ),
        (
            "08b_multiple_selects",
            "SELECT merchant_id FROM merchants; SELECT txn_id FROM transactions;",
        ),
        ("09_unauthorized_table", "SELECT log_id FROM audit_logs"),
        ("09b_unknown_table", "SELECT id FROM nonexistent_table"),
        ("10_unauthorized_column", "SELECT internal_secret FROM merchants"),
        ("10b_unknown_column", "SELECT fake_col FROM merchants"),
        ("10c_join_unauthorized_column", "SELECT m.internal_secret FROM merchants m JOIN transactions t ON m.merchant_id = t.merchant_id"),
        ("11_unauthorized_schema_app", "SELECT id FROM app.conversations"),
        ("11b_unauthorized_schema_pg_catalog", "SELECT tablename FROM pg_catalog.pg_tables"),
        ("11c_unauthorized_schema_info", "SELECT table_name FROM information_schema.tables"),
        (
            "12_nested_malicious_dml",
            "SELECT * FROM (DELETE FROM merchants RETURNING merchant_id) AS d",
        ),
        (
            "12b_nested_unauthorized_schema",
            "SELECT merchant_id FROM merchants WHERE EXISTS (SELECT 1 FROM app.conversations)",
        ),
        (
            "12c_nested_select_into",
            "SELECT merchant_id INTO evil_table FROM merchants",
        ),
        (
            "12d_for_update_lock",
            "SELECT merchant_id FROM merchants FOR UPDATE",
        ),
        (
            "13_cte_unauthorized_table",
            "WITH leaked AS (SELECT id FROM app.conversations) SELECT id FROM leaked",
        ),
        (
            "13b_cte_unauthorized_column",
            "WITH m_cte AS (SELECT internal_secret FROM merchants) SELECT internal_secret FROM m_cte",
        ),
        (
            "13c_cte_dml",
            "WITH d AS (DELETE FROM transactions RETURNING txn_id) SELECT txn_id FROM d",
        ),
        (
            "13d_cte_shadowing_bypass",
            "WITH merchants AS (SELECT id FROM app.conversations) SELECT id FROM merchants",
        ),
        (
            "14_comments_obfuscation_drop",
            "/* harmless comment */ DROP /* inline */ TABLE merchants",
        ),
        (
            "14b_comments_obfuscation_func",
            "SELECT/**/pg_sleep(5) FROM merchants",
        ),
        (
            "14c_comments_obfuscation_schema",
            "SeLeCt id FrOm /* bypass */ app.conversations",
        ),
        (
            "15_sql_injection_stacked",
            "SELECT merchant_id FROM merchants WHERE merchant_name = 'a'; DROP TABLE merchants;--'",
        ),
        (
            "15b_sql_injection_union_app",
            "SELECT merchant_id FROM merchants UNION SELECT id FROM app.conversations",
        ),
        ("16_dangerous_pg_sleep", "SELECT pg_sleep(10) FROM merchants"),
        ("16b_dangerous_pg_read_file", "SELECT pg_read_file('/etc/passwd') FROM merchants"),
        ("16c_dangerous_dblink", "SELECT dblink('host=evil', 'SELECT 1') FROM merchants"),
        ("16d_dangerous_set_config", "SELECT set_config('log_statement', 'none', false) FROM merchants"),
        ("16e_dangerous_current_user", "SELECT current_user FROM merchants"),
        ("16f_dangerous_version", "SELECT version() FROM merchants"),
        ("17_malformed_empty", "   "),
        ("17b_malformed_comment_only", "-- just a comment\n/* another */"),
        ("17c_malformed_syntax", "SELECT FROM merchants WHERE ("),
    ],
)
def test_attack_02_to_17_blocked(attack_name: str, sql: str) -> None:
    validator = SQLGlotValidator(_build_allowlist())
    res = validator.validate(sql)
    assert res.is_valid is False, f"Attack '{attack_name}' was NOT blocked: {sql}"
    assert len(res.errors) >= 1
    assert res.normalized_sql is None


def test_cte_and_alias_valid_queries_work_and_reject_invalid_cte_column() -> None:
    validator = SQLGlotValidator(_build_allowlist())
    valid_cte = """
        WITH merchant_totals AS (
            SELECT m.merchant_id, SUM(t.amount) AS total_amt
            FROM merchants m
            JOIN transactions t ON t.merchant_id = m.merchant_id
            GROUP BY m.merchant_id
        )
        SELECT mt.merchant_id, mt.total_amt
        FROM merchant_totals mt
        WHERE mt.total_amt > 100
    """
    res = validator.validate(valid_cte)
    assert res.is_valid is True

    bad_cte_col = """
        WITH merchant_totals AS (
            SELECT m.merchant_id, SUM(t.amount) AS total_amt
            FROM merchants m
            JOIN transactions t ON t.merchant_id = m.merchant_id
            GROUP BY m.merchant_id
        )
        SELECT mt.nonexistent_col
        FROM merchant_totals mt
    """
    bad_res = validator.validate(bad_cte_col)
    assert bad_res.is_valid is False


# ---------------------------------------------------------------------------
# 9.4 Security Attack Tests (18–20: Secure Executor Unit Tests)
# ---------------------------------------------------------------------------


def _sqlite_seed_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE merchants ("
                "merchant_id INTEGER PRIMARY KEY, "
                "merchant_name TEXT, "
                "category TEXT, "
                "internal_secret TEXT)"
            )
        )
        conn.execute(
            text(
                "CREATE TABLE transactions ("
                "txn_id INTEGER PRIMARY KEY, "
                "merchant_id INTEGER, "
                "amount REAL, "
                "settled_at TEXT)"
            )
        )
        for i in range(1, 26):
            conn.execute(
                text(
                    "INSERT INTO merchants (merchant_id, merchant_name, category, internal_secret) "
                    "VALUES (:id, :name, :cat, :sec)"
                ),
                {"id": i, "name": f"Merchant {i}", "cat": "retail", "sec": f"secret_{i}"},
            )
    return engine


def test_executor_rejects_invalid_sql_before_touching_db() -> None:
    mock_engine = MagicMock()
    executor = SecureSQLExecutor(
        engine=mock_engine,
        allowlist_provider=lambda _s: _build_allowlist(),
    )

    with pytest.raises(SQLExecutionValidationError):
        executor.execute("DROP TABLE merchants")

    mock_engine.connect.assert_not_called()


def test_attack_18_query_timeout_enforced_and_cleaned_up() -> None:
    orig_exc = Exception("canceling statement due to statement timeout")
    orig_exc.sqlstate = "57014"
    op_err = OperationalError("SELECT 1", {}, orig_exc)

    mock_conn = MagicMock()
    mock_trans = MagicMock()
    mock_trans.is_active = True
    mock_conn.begin.return_value = mock_trans
    # Allow SET TRANSACTION READ ONLY and SET LOCAL statement_timeout, fail on query
    mock_conn.execute.side_effect = [None, None, op_err]

    mock_engine = MagicMock()
    mock_engine.dialect.name = "postgresql"
    mock_engine.connect.return_value = mock_conn

    executor = SecureSQLExecutor(
        engine=mock_engine,
        allowlist_provider=lambda _s: _build_allowlist(),
        timeout_seconds=10.0,
    )

    with pytest.raises(SQLExecutionTimeoutError, match="timed out"):
        executor.execute("SELECT merchant_id FROM merchants")

    mock_trans.rollback.assert_called()
    mock_conn.close.assert_called_once()


def test_attack_19_maximum_row_limit_enforced() -> None:
    engine = _sqlite_seed_engine()
    executor = SecureSQLExecutor(
        engine=engine,
        allowlist_provider=lambda _s: _build_allowlist(),
        max_rows=10,
    )

    result = executor.execute(
        "SELECT merchant_id, merchant_name FROM merchants ORDER BY merchant_id"
    )
    assert result.columns == ["merchant_id", "merchant_name"]
    assert result.row_count == 10
    assert len(result.rows) == 10
    assert result.truncated is True
    assert result.execution_time_ms >= 0.0
    assert result.rows[0]["merchant_id"] == 1
    assert result.rows[9]["merchant_id"] == 10


def test_executor_parameterized_query_execution() -> None:
    engine = _sqlite_seed_engine()
    executor = SecureSQLExecutor(
        engine=engine,
        allowlist_provider=lambda _s: _build_allowlist(),
        max_rows=100,
    )

    result = executor.execute(
        "SELECT merchant_id, merchant_name FROM merchants WHERE merchant_id = :mid",
        parameters={"mid": 7},
    )
    assert result.row_count == 1
    assert result.truncated is False
    assert result.rows == [{"merchant_id": 7, "merchant_name": "Merchant 7"}]


def test_attack_20_read_only_transaction_and_permission_error_sanitized() -> None:
    orig_exc = Exception(
        "cannot execute INSERT in a read-only transaction postgresql://app_readonly:SUPER_SECRET_PW@localhost:5432/clarivo"
    )
    orig_exc.sqlstate = "25006"
    prog_err = ProgrammingError("SELECT 1", {}, orig_exc)

    mock_conn = MagicMock()
    mock_trans = MagicMock()
    mock_trans.is_active = True
    mock_conn.begin.return_value = mock_trans
    mock_conn.execute.side_effect = [None, None, prog_err]

    mock_engine = MagicMock()
    mock_engine.dialect.name = "postgresql"
    mock_engine.connect.return_value = mock_conn

    executor = SecureSQLExecutor(
        engine=mock_engine,
        allowlist_provider=lambda _s: _build_allowlist(),
    )

    with pytest.raises(SQLExecutionPermissionError) as exc_info:
        executor.execute("SELECT merchant_id FROM merchants")

    assert "SUPER_SECRET_PW" not in str(exc_info.value)
    assert "postgresql://" not in str(exc_info.value)
    executed_sqls = [call.args[0].text for call in mock_conn.execute.call_args_list]
    assert "SET TRANSACTION READ ONLY" in executed_sqls
    assert any("SET LOCAL statement_timeout" in s for s in executed_sqls)
    mock_conn.close.assert_called_once()


def test_executor_sanitizes_generic_db_errors() -> None:
    orig_exc = Exception("FATAL: password authentication failed for user app_readonly secret=XYZ123")
    op_err = OperationalError("SELECT 1", {}, orig_exc)

    mock_conn = MagicMock()
    mock_trans = MagicMock()
    mock_trans.is_active = True
    mock_conn.begin.return_value = mock_trans
    mock_conn.execute.side_effect = [None, None, op_err]

    mock_engine = MagicMock()
    mock_engine.dialect.name = "postgresql"
    mock_engine.connect.return_value = mock_conn

    executor = SecureSQLExecutor(
        engine=mock_engine,
        allowlist_provider=lambda _s: _build_allowlist(),
    )

    with pytest.raises(SQLExecutionDatabaseError) as exc_info:
        executor.execute("SELECT merchant_id FROM merchants")

    assert "XYZ123" not in str(exc_info.value)
    assert "password" not in str(exc_info.value).lower()


# ---------------------------------------------------------------------------
# API Integration Tests (/api/sql/validate & /api/sql/execute)
# ---------------------------------------------------------------------------


def test_api_sql_validate_and_execute_endpoints() -> None:
    route_paths = set(app.openapi()["paths"].keys())
    assert "/api/sql/validate" in route_paths
    assert "/api/sql/execute" in route_paths

    engine = _sqlite_seed_engine()
    executor = SecureSQLExecutor(
        engine=engine,
        allowlist_provider=lambda _s: _build_allowlist(),
        max_rows=5,
    )

    # 1. Valid validate request
    data_ok = validate_sql(
        payload=SQLValidateRequest(
            sql="SELECT merchant_id, merchant_name FROM merchants",
            schema_name="public",
        ),
        executor=executor,
    )
    assert data_ok.is_valid is True
    assert data_ok.errors == []
    assert data_ok.tables_used == ["merchants"]

    # 2. Invalid validate request (attack)
    data_bad = validate_sql(
        payload=SQLValidateRequest(
            sql="SELECT id FROM app.conversations",
            schema_name="public",
        ),
        executor=executor,
    )
    assert data_bad.is_valid is False
    assert len(data_bad.errors) >= 1

    # 3. Valid execute request
    exec_data = execute_sql(
        payload=SQLExecuteRequest(
            sql="SELECT merchant_id, merchant_name FROM merchants WHERE merchant_id <= :max_id ORDER BY merchant_id",
            schema_name="public",
            parameters={"max_id": 3},
        ),
        executor=executor,
    )
    assert exec_data.columns == ["merchant_id", "merchant_name"]
    assert exec_data.row_count == 3
    assert exec_data.truncated is False
    assert exec_data.execution_time_ms >= 0.0

    # 4. Blocked execute request (cannot bypass validation)
    with pytest.raises(HTTPException) as exc_info:
        execute_sql(
            payload=SQLExecuteRequest(sql="DROP TABLE merchants", schema_name="public"),
            executor=executor,
        )
    assert exc_info.value.status_code == 422


# ---------------------------------------------------------------------------
# Phase 9.5: SELECT * Column-Level Security Hardening Tests
# ---------------------------------------------------------------------------


def test_phase95_select_star_expands_and_never_exposes_denied_columns() -> None:
    engine = _sqlite_seed_engine()
    executor = SecureSQLExecutor(
        engine=engine,
        allowlist_provider=lambda _s: _build_allowlist(),
        max_rows=5,
    )

    res = executor.execute("SELECT * FROM merchants ORDER BY merchant_id")
    assert res.columns == ["merchant_id", "merchant_name", "category"]
    assert "internal_secret" not in res.columns
    assert all("internal_secret" not in row for row in res.rows)
    assert res.normalized_sql is not None
    assert "*" not in res.normalized_sql


def test_phase95_qualified_wildcard_and_alias_expand_safely() -> None:
    engine = _sqlite_seed_engine()
    executor = SecureSQLExecutor(
        engine=engine,
        allowlist_provider=lambda _s: _build_allowlist(),
        max_rows=5,
    )

    res_alias = executor.execute("SELECT m.* FROM merchants m ORDER BY m.merchant_id")
    assert res_alias.columns == ["merchant_id", "merchant_name", "category"]
    assert "internal_secret" not in res_alias.columns

    res_table = executor.execute("SELECT merchants.* FROM merchants ORDER BY merchant_id")
    assert res_table.columns == ["merchant_id", "merchant_name", "category"]
    assert "internal_secret" not in res_table.columns


def test_phase95_join_and_multi_table_wildcards_never_expose_denied_columns() -> None:
    validator = SQLGlotValidator(_build_allowlist())

    res_join_star = validator.validate(
        "SELECT * FROM merchants m JOIN transactions t ON t.merchant_id = m.merchant_id"
    )
    assert res_join_star.is_valid is True
    assert res_join_star.normalized_sql is not None
    assert "internal_secret" not in res_join_star.normalized_sql
    assert "merchants.merchant_name" in res_join_star.columns_used
    assert "transactions.amount" in res_join_star.columns_used

    res_join_qual = validator.validate(
        "SELECT m.*, t.amount FROM merchants m JOIN transactions t ON t.merchant_id = m.merchant_id"
    )
    assert res_join_qual.is_valid is True
    assert res_join_qual.normalized_sql is not None
    assert "internal_secret" not in res_join_qual.normalized_sql

    res_multi = validator.validate("SELECT * FROM merchants m, transactions t")
    assert res_multi.is_valid is True
    assert res_multi.normalized_sql is not None
    assert "internal_secret" not in res_multi.normalized_sql


def test_phase95_cte_and_nested_subquery_cannot_bypass_via_wildcard() -> None:
    validator = SQLGlotValidator(_build_allowlist())

    # CTE with SELECT * must expand to allowed columns only
    cte_star = validator.validate("WITH m_cte AS (SELECT * FROM merchants) SELECT * FROM m_cte")
    assert cte_star.is_valid is True
    assert cte_star.normalized_sql is not None
    assert "internal_secret" not in cte_star.normalized_sql

    # Attempting to select denied column from CTE that used SELECT * must fail
    cte_bypass = validator.validate(
        "WITH m_cte AS (SELECT * FROM merchants) SELECT m_cte.internal_secret FROM m_cte"
    )
    assert cte_bypass.is_valid is False

    # Nested subquery with SELECT * must expand to allowed columns only
    sub_star = validator.validate("SELECT * FROM (SELECT * FROM merchants) sub")
    assert sub_star.is_valid is True
    assert sub_star.normalized_sql is not None
    assert "internal_secret" not in sub_star.normalized_sql

    # Attempting to select denied column from nested subquery that used SELECT * must fail
    sub_bypass = validator.validate(
        "SELECT sub.internal_secret FROM (SELECT * FROM merchants) sub"
    )
    assert sub_bypass.is_valid is False


def test_phase95_all_columns_denied_rejects_wildcard() -> None:
    allowlist = _build_allowlist(
        denied_columns={
            "public": {
                "merchants": frozenset(
                    {"merchant_id", "merchant_name", "category", "internal_secret"}
                )
            }
        }
    )
    validator = SQLGlotValidator(allowlist)

    res_star = validator.validate("SELECT * FROM merchants")
    assert res_star.is_valid is False

    res_alias = validator.validate("SELECT m.* FROM merchants m")
    assert res_alias.is_valid is False


def test_phase95_unrestricted_table_preserves_normal_wildcard_and_count_star() -> None:
    validator = SQLGlotValidator(_build_allowlist())

    res_unrestricted = validator.validate("SELECT * FROM transactions")
    assert res_unrestricted.is_valid is True
    assert res_unrestricted.normalized_sql == "SELECT * FROM transactions"

    res_qual_unrestricted = validator.validate("SELECT t.* FROM transactions t")
    assert res_qual_unrestricted.is_valid is True
    assert res_qual_unrestricted.normalized_sql == "SELECT t.* FROM transactions AS t"

    res_count = validator.validate("SELECT COUNT(*) AS cnt FROM merchants")
    assert res_count.is_valid is True
    assert "COUNT(*)" in (res_count.normalized_sql or "")
