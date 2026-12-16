from __future__ import annotations

import base64
import math
import uuid
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from app.schemas.result_models import ColumnDataType, FormattedColumn, FormattedResult
from app.schemas.sql_models import SQLExecutionResult


def serialize_value(value: Any) -> Any:
    """Convert a PostgreSQL/Python value into a JSON-safe representation."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return value
    if isinstance(value, Decimal):
        if value.is_nan() or value.is_infinite():
            return None
        if value == value.to_integral_value():
            return int(value)
        return float(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, time):
        return value.isoformat()
    if isinstance(value, timedelta):
        return value.total_seconds()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return base64.b64encode(bytes(value)).decode("ascii")
    if isinstance(value, dict):
        return {str(k): serialize_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serialize_value(item) for item in value]
    return str(value)


def _classify_value(value: Any) -> ColumnDataType:
    """Classify a single non-null Python value into a ColumnDataType."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float, Decimal)):
        return "numeric"
    if isinstance(value, datetime):
        return "datetime"
    if isinstance(value, date):
        return "date"
    if isinstance(value, time):
        return "time"
    if isinstance(value, (dict, list, tuple)):
        return "json"
    if isinstance(value, (bytes, bytearray, memoryview)):
        return "binary"
    return "text"


def infer_column_type(rows: list[dict[str, Any]], column_name: str) -> ColumnDataType:
    """Infer a column's data type from its non-null raw values."""
    observed: set[ColumnDataType] = set()
    for row in rows:
        val = row.get(column_name)
        if val is None:
            continue
        observed.add(_classify_value(val))
        if len(observed) > 1:
            return "text"
    if not observed:
        return "null"
    return next(iter(observed))


class ResultFormatter:
    """Formats SQLExecutionResult into a consistent, JSON-safe FormattedResult."""

    def format(
        self,
        execution_result: SQLExecutionResult,
        *,
        max_rows: int | None = None,
    ) -> FormattedResult:
        """Convert SQLExecutionResult into structured JSON-safe rows and column metadata."""
        raw_rows = execution_result.rows
        truncated = execution_result.truncated

        if max_rows is not None and max_rows >= 0 and len(raw_rows) > max_rows:
            raw_rows = raw_rows[:max_rows]
            truncated = True

        column_names = list(execution_result.columns)
        if not column_names and raw_rows:
            column_names = list(raw_rows[0].keys())

        formatted_columns = [
            FormattedColumn(
                name=col_name,
                data_type=infer_column_type(raw_rows, col_name),
            )
            for col_name in column_names
        ]

        formatted_rows: list[dict[str, Any]] = [
            {col_name: serialize_value(row.get(col_name)) for col_name in column_names}
            for row in raw_rows
        ]

        row_count = len(formatted_rows)
        metadata: dict[str, Any] = {
            "execution_time_ms": execution_result.execution_time_ms,
            "is_empty": row_count == 0,
            "column_count": len(formatted_columns),
        }
        if execution_result.normalized_sql is not None:
            metadata["normalized_sql"] = execution_result.normalized_sql
        if max_rows is not None:
            metadata["max_rows"] = max_rows

        return FormattedResult(
            columns=formatted_columns,
            rows=formatted_rows,
            row_count=row_count,
            truncated=truncated,
            metadata=metadata,
        )
