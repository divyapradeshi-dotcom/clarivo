from __future__ import annotations

import json
import logging
from collections.abc import Iterable
from typing import Any

from app.llm.base import LLMGenerationConfig, LLMProvider
from app.llm.factory import get_llm_provider
from app.schemas.conversation_models import SlotData
from app.schemas.result_models import (
    FormattedResult,
    LLMSummaryOutput,
    ResultSummary,
    VisualizationConfig,
)

logger = logging.getLogger(__name__)

MAX_LLM_SAMPLE_ROWS = 20
DEFAULT_SUMMARY_TIMEOUT_SECONDS = 5.0

_DEFAULT_SENSITIVE_COLUMNS: frozenset[str] = frozenset(
    {
        "password",
        "password_hash",
        "secret",
        "token",
        "api_key",
        "ssn",
        "credit_card",
        "card_number",
        "cvv",
        "bank_account",
    }
)

_SUMMARY_SYSTEM_PROMPT = """You are Clarivo's analytical result summarizer.
Summarize the SQL query result accurately in plain English.
Rules:
1. Only state numbers, categories, dates, and facts directly present in the provided sample rows and metadata.
2. NEVER invent, extrapolate, or guess numbers that are not in the data.
3. Highlight the main result, key values, and any clear trend supported by the sample rows.
4. Do not draw unsupported causal conclusions.
5. List any assumptions or defaults applied (such as all-time data when no time filter is present, or row truncation).
"""


def _format_number(val: int | float) -> str:
    if isinstance(val, int):
        return f"{val:,}"
    if val.is_integer():
        return f"{int(val):,}"
    return f"{val:,.2f}"


def _build_assumptions(
    *,
    formatted: FormattedResult,
    resolved_slots: dict[str, SlotData | Any] | None = None,
    sql: str | None = None,
) -> list[str]:
    assumptions: list[str] = []
    slots = resolved_slots or {}

    has_time_slot = any(k in slots for k in ("time_range", "year", "date_range"))
    sql_lower = (sql or "").lower()
    has_sql_time_filter = any(
        tok in sql_lower for tok in ("where", "date_trunc", "between", "year", "month")
    )
    if not has_time_slot and not has_sql_time_filter:
        assumptions.append("No time filter was applied, so results cover all-time data.")
    elif has_time_slot:
        time_val = slots.get("time_range") or slots.get("year") or slots.get("date_range")
        raw_val = time_val.slot_value if isinstance(time_val, SlotData) else time_val
        if raw_val is not None:
            assumptions.append(f"Time scope applied: {raw_val}.")

    if "limit" in slots:
        limit_val = slots["limit"]
        raw_limit = limit_val.slot_value if isinstance(limit_val, SlotData) else limit_val
        if raw_limit is not None:
            assumptions.append(f"Result limit applied: top {raw_limit} rows.")

    if formatted.truncated:
        assumptions.append(
            f"Results were truncated at the maximum row cap ({formatted.row_count} rows returned)."
        )

    if not assumptions:
        assumptions.append("Results reflect the exact read-only query output against the current dataset.")
    return assumptions


def _filter_blocked_columns(
    columns: list[str],
    rows: list[dict[str, Any]],
    blocked_columns: Iterable[str] | None = None,
) -> tuple[list[str], list[dict[str, Any]]]:
    blocked = {c.strip().lower() for c in (blocked_columns or ()) if c and c.strip()}
    blocked |= _DEFAULT_SENSITIVE_COLUMNS

    safe_cols = [c for c in columns if c.strip().lower() not in blocked]
    safe_set = set(safe_cols)
    safe_rows = [
        {k: v for k, v in row.items() if k in safe_set}
        for row in rows
    ]
    return safe_cols, safe_rows


class SummaryGenerator:
    """Generates natural-language summaries with Gemini for multi-row results and deterministic fallback."""

    def __init__(
        self,
        *,
        provider: LLMProvider | None = None,
        timeout_seconds: float = DEFAULT_SUMMARY_TIMEOUT_SECONDS,
    ) -> None:
        self._provider = provider
        self._timeout_seconds = timeout_seconds

    def _get_provider(self) -> LLMProvider:
        if self._provider is None:
            self._provider = get_llm_provider()
        return self._provider

    def generate(
        self,
        *,
        question: str,
        formatted: FormattedResult,
        visualization: VisualizationConfig | None = None,
        resolved_slots: dict[str, SlotData | Any] | None = None,
        sql: str | None = None,
        blocked_columns: Iterable[str] | None = None,
    ) -> ResultSummary:
        """Generate a summary using deterministic rules for empty/single-row and Gemini for multi-row."""
        assumptions = _build_assumptions(
            formatted=formatted,
            resolved_slots=resolved_slots,
            sql=sql,
        )

        # Deterministic (no LLM) for empty results
        if formatted.row_count == 0:
            return ResultSummary(
                summary=(
                    f"No matching records were found for \"{question}\". "
                    f"Assumptions: {' '.join(assumptions)}"
                ),
                assumptions=assumptions,
                source="deterministic",
            )

        # Deterministic (no LLM) for single-row / single-value results
        if formatted.row_count == 1:
            return self._deterministic_single_row_summary(
                question=question,
                formatted=formatted,
                assumptions=assumptions,
            )

        # Multi-row results: try Gemini with short timeout, fall back to deterministic on any error
        try:
            return self._gemini_summary(
                question=question,
                formatted=formatted,
                visualization=visualization,
                assumptions=assumptions,
                blocked_columns=blocked_columns,
            )
        except Exception as exc:
            logger.warning("Gemini summary failed; using deterministic fallback: %s", exc)
            return self._deterministic_multi_row_summary(
                question=question,
                formatted=formatted,
                visualization=visualization,
                assumptions=assumptions,
            )

    def generate_error_summary(self, *, reason: str | None = None) -> ResultSummary:
        """Return a deterministic, safe summary for error responses (no LLM)."""
        message = reason or "The query could not be completed. Please rephrase or try again."
        return ResultSummary(
            summary=message,
            assumptions=[],
            source="deterministic",
        )

    def _gemini_summary(
        self,
        *,
        question: str,
        formatted: FormattedResult,
        visualization: VisualizationConfig | None,
        assumptions: list[str],
        blocked_columns: Iterable[str] | None,
    ) -> ResultSummary:
        col_names = [c.name for c in formatted.columns]
        sample_raw = formatted.rows[:MAX_LLM_SAMPLE_ROWS]
        safe_cols, safe_rows = _filter_blocked_columns(
            col_names,
            sample_raw,
            blocked_columns=blocked_columns,
        )

        payload = {
            "question": question,
            "columns": safe_cols,
            "total_row_count": formatted.row_count,
            "truncated": formatted.truncated,
            "chart_type": visualization.chart_type if visualization else "table",
            "sample_row_count": len(safe_rows),
            "sample_rows": safe_rows,
            "applied_assumptions": assumptions,
        }
        user_prompt = (
            "Summarize the following query result strictly from the data provided:\n"
            f"{json.dumps(payload, default=str)}"
        )

        config = LLMGenerationConfig(
            temperature=0.0,
            timeout_seconds=self._timeout_seconds,
            max_retries=0,
        )
        provider = self._get_provider()
        llm_out = provider.generate_structured_output(
            system_prompt=_SUMMARY_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_model=LLMSummaryOutput,
            config=config,
        )

        merged_assumptions = list(dict.fromkeys([*assumptions, *llm_out.assumptions]))
        return ResultSummary(
            summary=llm_out.summary.strip(),
            assumptions=merged_assumptions,
            source="gemini",
        )

    def _deterministic_single_row_summary(
        self,
        *,
        question: str,
        formatted: FormattedResult,
        assumptions: list[str],
    ) -> ResultSummary:
        row = formatted.rows[0]
        if len(formatted.columns) == 1:
            col = formatted.columns[0]
            val = row.get(col.name)
            label = col.name.replace("_", " ")
            if val is None:
                text = f"The query returned 1 row, but '{label}' is NULL (no value)."
            elif isinstance(val, (int, float)) and not isinstance(val, bool):
                text = f"The {label} is {_format_number(val)}."
            else:
                text = f"The {label} is {val}."
        else:
            parts = []
            for col in formatted.columns[:5]:
                val = row.get(col.name)
                if isinstance(val, (int, float)) and not isinstance(val, bool):
                    parts.append(f"{col.name.replace('_', ' ')}: {_format_number(val)}")
                elif val is not None:
                    parts.append(f"{col.name.replace('_', ' ')}: {val}")
                else:
                    parts.append(f"{col.name.replace('_', ' ')}: NULL")
            text = f"Found 1 matching record ({'; '.join(parts)})."

        return ResultSummary(
            summary=f"{text} Assumptions: {' '.join(assumptions)}",
            assumptions=assumptions,
            source="deterministic",
        )

    def _deterministic_multi_row_summary(
        self,
        *,
        question: str,
        formatted: FormattedResult,
        visualization: VisualizationConfig | None,
        assumptions: list[str],
    ) -> ResultSummary:
        parts = [f"Returned {formatted.row_count} rows"]
        if formatted.truncated:
            parts[0] += " (truncated at row limit)"
        parts[0] += "."

        numeric_cols = [c.name for c in formatted.columns if c.data_type == "numeric"]
        if numeric_cols:
            primary = numeric_cols[0]
            nums = [
                row[primary]
                for row in formatted.rows
                if isinstance(row.get(primary), (int, float))
                and not isinstance(row.get(primary), bool)
            ]
            if nums:
                label = primary.replace("_", " ")
                parts.append(
                    f"For {label}, values range from {_format_number(min(nums))} "
                    f"to {_format_number(max(nums))}."
                )

        if visualization and visualization.chart_type == "bar" and visualization.series:
            top = visualization.series[0]
            x_col = visualization.x_field
            y_col = visualization.y_fields[0] if visualization.y_fields else None
            if x_col and y_col and top.get(x_col) is not None and isinstance(top.get(y_col), (int, float)):
                parts.append(
                    f"Top {x_col.replace('_', ' ')} is {top[x_col]} "
                    f"with {_format_number(top[y_col])}."
                )
        elif visualization and visualization.chart_type == "line" and len(visualization.series) >= 2:
            x_col = visualization.x_field
            y_col = visualization.y_fields[0] if visualization.y_fields else None
            first = visualization.series[0]
            last = visualization.series[-1]
            if x_col and y_col:
                parts.append(
                    f"Time series spans from {first.get(x_col)} to {last.get(x_col)}."
                )

        parts.append(f"Assumptions: {' '.join(assumptions)}")
        return ResultSummary(
            summary=" ".join(parts),
            assumptions=assumptions,
            source="deterministic",
        )
