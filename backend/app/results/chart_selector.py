from __future__ import annotations

import re
from typing import Any

from app.schemas.result_models import (
    FormattedColumn,
    FormattedResult,
    KPIData,
    VisualizationConfig,
)

MAX_CHART_POINTS = 50
MAX_BAR_CATEGORIES = 20

_ISO_DATE_RE = re.compile(
    r"^\d{4}-\d{2}(?:-\d{2})?(?:[T ]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?$"
)
_DATE_NAME_HINTS = ("date", "time", "timestamp", "month", "day", "week", "year", "period", "quarter")


def _humanize_label(name: str) -> str:
    return name.replace("_", " ").strip().title() or name


def _infer_unit(column_name: str) -> str | None:
    lowered = column_name.lower()
    if any(tok in lowered for tok in ("percent", "pct", "rate", "ratio")):
        return "%"
    if any(tok in lowered for tok in ("revenue", "sales", "amount", "price", "cost", "payment", "total_value")):
        return "currency"
    return None


def _is_date_column(col: FormattedColumn, rows: list[dict[str, Any]]) -> bool:
    if col.data_type in {"date", "datetime"}:
        return True
    if col.data_type != "text":
        return False
    lowered = col.name.lower()
    if not any(hint in lowered for hint in _DATE_NAME_HINTS):
        return False
    non_null = [row.get(col.name) for row in rows if row.get(col.name) is not None]
    if not non_null:
        return False
    return all(isinstance(val, str) and bool(_ISO_DATE_RE.match(val.strip())) for val in non_null)


def _build_title(question: str | None, fallback: str) -> str:
    if question and question.strip():
        cleaned = question.strip().rstrip("?.!")
        if len(cleaned) <= 80:
            return cleaned
        return cleaned[:77].rstrip() + "..."
    return fallback


class ChartSelector:
    """Deterministic visualization selector producing generic frontend-agnostic configs."""

    def select(
        self,
        formatted: FormattedResult,
        *,
        question: str | None = None,
    ) -> VisualizationConfig:
        """Choose kpi, line, bar, or table based on deterministic schema and row rules."""
        if formatted.row_count == 0 or not formatted.columns:
            return VisualizationConfig(
                chart_type="table",
                title=_build_title(question, "Query Results"),
            )

        numeric_cols = [c for c in formatted.columns if c.data_type == "numeric"]
        date_cols = [c for c in formatted.columns if _is_date_column(c, formatted.rows)]
        date_col_names = {c.name for c in date_cols}
        category_cols = [
            c
            for c in formatted.columns
            if c.data_type in {"text", "boolean"} and c.name not in date_col_names
        ]

        # Rule 1: 1 row and 1 numeric column -> KPI
        if (
            formatted.row_count == 1
            and len(formatted.columns) == 1
            and len(numeric_cols) == 1
        ):
            kpi_col = numeric_cols[0]
            kpi_val = formatted.rows[0].get(kpi_col.name)
            if kpi_val is not None:
                return VisualizationConfig(
                    chart_type="kpi",
                    title=_build_title(question, _humanize_label(kpi_col.name)),
                    y_fields=[kpi_col.name],
                    kpi=KPIData(
                        label=_humanize_label(kpi_col.name),
                        value=kpi_val,
                        unit=_infer_unit(kpi_col.name),
                    ),
                )

        # Rule 2: date/time column + numeric column(s) -> Line chart
        if date_cols and numeric_cols:
            x_col = date_cols[0].name
            y_names = [c.name for c in numeric_cols]
            points = [
                {x_col: row.get(x_col), **{y: row.get(y) for y in y_names}}
                for row in formatted.rows
                if row.get(x_col) is not None
            ]
            if points:
                points.sort(key=lambda item: str(item[x_col]))
                return VisualizationConfig(
                    chart_type="line",
                    title=_build_title(
                        question,
                        f"{', '.join(_humanize_label(y) for y in y_names)} over {_humanize_label(x_col)}",
                    ),
                    x_field=x_col,
                    y_fields=y_names,
                    series=points[:MAX_CHART_POINTS],
                )

        # Rule 3: text/category column + numeric column with <= 20 categories -> Bar chart
        if category_cols and numeric_cols:
            cat_col = category_cols[0].name
            y_names = [c.name for c in numeric_cols]
            primary_y = y_names[0]

            valid_rows = [
                row
                for row in formatted.rows
                if row.get(cat_col) is not None
            ]
            distinct_categories = {row.get(cat_col) for row in valid_rows}
            if 1 <= len(distinct_categories) <= MAX_BAR_CATEGORIES:
                points = [
                    {cat_col: row.get(cat_col), **{y: row.get(y) for y in y_names}}
                    for row in valid_rows
                ]
                points.sort(
                    key=lambda item: (
                        item.get(primary_y) is not None,
                        item.get(primary_y) if item.get(primary_y) is not None else 0,
                    ),
                    reverse=True,
                )
                return VisualizationConfig(
                    chart_type="bar",
                    title=_build_title(
                        question,
                        f"{_humanize_label(primary_y)} by {_humanize_label(cat_col)}",
                    ),
                    x_field=cat_col,
                    y_fields=y_names,
                    series=points[:MAX_CHART_POINTS],
                )

        # Rule 4: Anything else -> Table only
        return VisualizationConfig(
            chart_type="table",
            title=_build_title(question, "Query Results"),
        )
