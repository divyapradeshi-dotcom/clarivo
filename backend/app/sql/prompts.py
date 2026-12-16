from __future__ import annotations

import json
from typing import Any

from app.schemas.conversation_models import MessageOut, SlotData
from app.schemas.schema_models import DatabaseSchema
from app.schemas.sql_models import ResolvedDateRange
from app.services.schema_formatter import format_schema_for_llm
from app.sql.few_shot import FewShotExample, select_relevant_few_shot_examples

SQL_GENERATION_SYSTEM_PROMPT = """You are Clarivo's PostgreSQL Text-to-SQL generation engine.
Your ONLY job is to generate a single, read-only PostgreSQL SELECT (or WITH ... SELECT) query and return structured JSON matching the SQLGenerationResponse schema.
You do NOT execute SQL. You only generate SQL for downstream validation.

STRICT GENERATION RULES:
1. Generate PostgreSQL-compatible SQL ONLY.
2. Use ONLY tables and columns present in the supplied database schema. NEVER invent tables, columns, or relationships.
3. Use exact JOIN relationships from the supplied foreign keys; avoid unnecessary JOINs.
4. Use explicit column names instead of SELECT * whenever possible.
5. Use correct aggregation functions and include all non-aggregated SELECT columns in GROUP BY.
6. Use named bind parameters (e.g., :start_date, :end_date_exclusive, :limit_val, :filter_val) in the SQL and include their values in the `parameters` object.
7. If a resolved date range is provided, use half-open intervals: `<date_col> >= :start_date AND <date_col> < :end_date_exclusive`.
8. Preserve the user's intended filters, grouping, sorting, and limits.
9. NEVER generate destructive or write SQL (no INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE, CREATE, GRANT, REVOKE, COPY, EXECUTE).
10. NEVER generate multiple SQL statements (no semicolon-separated statements).
11. If the request cannot be answered using the supplied schema or requires disambiguation, set `requires_clarification=true`, `sql=""`, and explain why in `clarification_reason` and `explanation`.
12. Few-shot examples are illustrative only; NEVER let an example override the actual supplied schema.
13. Return valid structured JSON output only."""


def _format_conversation_context(messages: list[MessageOut | dict[str, Any]] | None) -> str:
    if not messages:
        return "(none)"
    recent = messages[-6:]
    lines: list[str] = []
    for message in recent:
        if isinstance(message, dict):
            role = message.get("role", "")
            content = message.get("content", "")
        else:
            role = message.role
            content = message.content
        lines.append(f"- {role}: {content}")
    return "\n".join(lines)


def _format_resolved_slots(resolved_slots: dict[str, SlotData | Any] | None) -> str:
    if not resolved_slots:
        return "(none)"
    serialized: dict[str, Any] = {}
    for key, val in resolved_slots.items():
        if isinstance(val, SlotData):
            serialized[key] = val.slot_value
        else:
            serialized[key] = val
    return json.dumps(serialized, indent=2, default=str)


def _format_few_shot_examples(examples: list[FewShotExample]) -> str:
    if not examples:
        return "(none)"
    blocks: list[str] = []
    for i, ex in enumerate(examples, start=1):
        params_str = json.dumps(ex.parameters)
        blocks.append(
            f"Example {i} ({ex.category}):\n"
            f"Question: {ex.question}\n"
            f"SQL: {ex.sql}\n"
            f"Parameters: {params_str}"
        )
    return "\n\n".join(blocks)


def build_sql_generation_prompt(
    *,
    original_question: str,
    rewritten_question: str | None = None,
    schema: DatabaseSchema,
    formatted_schema: str | None = None,
    conversation_messages: list[MessageOut] | None = None,
    resolved_slots: dict[str, SlotData | Any] | None = None,
    resolved_date: ResolvedDateRange | None = None,
    few_shot_examples: list[FewShotExample] | None = None,
    validation_feedback: str | None = None,
) -> str:
    """Build the dynamic user prompt for PostgreSQL SQL generation."""
    effective_question = (rewritten_question or original_question).strip()
    schema_text = formatted_schema or format_schema_for_llm(schema)
    examples = (
        few_shot_examples
        if few_shot_examples is not None
        else select_relevant_few_shot_examples(
            question=effective_question,
            schema=schema,
            has_date_filter=resolved_date is not None,
            max_examples=3,
        )
    )

    date_block = (
        json.dumps(resolved_date.model_dump(exclude_none=True), indent=2)
        if resolved_date is not None
        else "(no date restriction)"
    )

    parts = [
        f"ORIGINAL QUESTION:\n{original_question.strip()}",
        f"CLARIFIED / EFFECTIVE QUESTION:\n{effective_question}",
        f"CONVERSATION CONTEXT:\n{_format_conversation_context(conversation_messages)}",
        f"RESOLVED SLOTS:\n{_format_resolved_slots(resolved_slots)}",
        f"RESOLVED DATE RANGE:\n{date_block}",
        f"DATABASE SCHEMA:\n{schema_text}",
        f"RELEVANT FEW-SHOT EXAMPLES:\n{_format_few_shot_examples(examples)}",
    ]

    if validation_feedback:
        parts.append(
            "PREVIOUS ATTEMPT VALIDATION FEEDBACK (FIX ALL ISSUES BELOW):\n"
            f"{validation_feedback.strip()}"
        )

    return "\n\n".join(parts)
