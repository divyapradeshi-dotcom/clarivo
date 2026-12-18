from __future__ import annotations

import json

from app.schemas.clarification_models import (
    BusinessDefinitionsConfig,
    ClarificationContext,
    SemanticContext,
    SemanticMapping,
)

SEMANTIC_ASSESSMENT_SYSTEM_PROMPT = """You are Clarivo's Clarification Engine for a Text-to-SQL assistant.

Your job is to inspect a user's natural-language database question against the ACTUAL PostgreSQL schema and decide:
1. Is the request supported by the available tables and columns? (is_supported = true/false)
2. Which business terms map to actual tables/columns? (detected_mappings)
3. What assumptions or ambiguities exist? (ambiguous_terms, missing_elements)
4. If clarification is genuinely needed, propose at most 2 concise clarification questions, each with 2-5 selectable options grounded in the actual schema.

STRICT RULES:
- NEVER invent tables, columns, or metrics that do not exist in the provided schema.
- Do NOT ask unnecessary questions when the schema already provides an unambiguous interpretation.
- Do NOT assume a default time period unless an explicit business rule is provided.
- Do NOT ask for optional details that would not materially change the SQL query.
- Ask AT MOST 2 clarification questions.
- NEVER re-ask questions that have already been answered in the session context or in the conversation history.
- If the user has already provided a detail in the question or conversation history, do not ask for it again.
- Never guess missing details silently; if important details are missing, ask for them.
- NEVER classify a harmless database question as unsupported or unsafe just because it mentions SQL/database terminology.
- If the question asks for data that clearly does not exist anywhere in the schema (e.g., employee salaries when there is no employee/payroll table), set is_supported=false and explain why in unsupported_reason.
- Do NOT generate SQL.
"""

QUESTION_REWRITE_SYSTEM_PROMPT = """You are Clarivo's Question Rewriter for a Text-to-SQL assistant.

Your job is to combine the user's original natural-language question, the resolved semantic mappings, and the user's clarification answers into ONE complete, unambiguous natural-language question.

STRICT RULES:
- Preserve the original user intent.
- Incorporate ALL provided clarification answers accurately.
- NEVER invent filter values, dates, metrics, or assumptions not stated by the user or explicit business rules.
- Do NOT modify the core meaning of the user's question.
- Populate resolved_metrics, filters, grouping, and time_range based strictly on the original question + answers.
- If any material ambiguity still remains after incorporating the answers, list it in remaining_ambiguities; otherwise leave remaining_ambiguities empty.
- Do NOT generate SQL.
"""


def build_semantic_assessment_prompt(
    *,
    question: str,
    formatted_schema: str,
    semantic_context: SemanticContext,
    business_config: BusinessDefinitionsConfig,
    session_context: ClarificationContext | None = None,
    conversation_history: list[dict[str, str]] | None = None,
) -> str:
    """Build the user prompt for LLM semantic & ambiguity assessment."""
    parts = [
        f"<user_question>\n{question.strip()}\n</user_question>",
        f"<database_schema>\n{formatted_schema.strip()}\n</database_schema>",
        "<deterministic_semantic_context>\n"
        + json.dumps(
            {
                "available_tables": semantic_context.available_tables,
                "known_mappings": [m.model_dump() for m in semantic_context.known_mappings],
                "ambiguous_terms": semantic_context.ambiguous_terms,
                "missing_elements": semantic_context.missing_elements,
                "assumptions": semantic_context.assumptions,
            },
            indent=2,
        )
        + "\n</deterministic_semantic_context>",
    ]

    if conversation_history:
        parts.append(
            "<conversation_history>\n"
            + json.dumps(conversation_history, indent=2)
            + "\n</conversation_history>"
        )

    if business_config.definitions or business_config.default_time_rule:
        parts.append(
            "<business_definitions>\n"
            + business_config.model_dump_json(indent=2)
            + "\n</business_definitions>"
        )

    if session_context and session_context.answered_questions:
        parts.append(
            "<already_answered>\n"
            + json.dumps(session_context.answered_questions, indent=2)
            + "\n</already_answered>"
        )

    return "\n\n".join(parts)


def build_question_rewrite_prompt(
    *,
    original_question: str,
    formatted_schema: str,
    semantic_mappings: list[SemanticMapping],
    answered_questions: dict[str, str],
) -> str:
    """Build the user prompt for LLM question rewriting."""
    parts = [
        f"<original_question>\n{original_question.strip()}\n</original_question>",
        f"<database_schema>\n{formatted_schema.strip()}\n</database_schema>",
        "<semantic_mappings>\n"
        + json.dumps([m.model_dump() for m in semantic_mappings], indent=2)
        + "\n</semantic_mappings>",
        "<clarification_answers>\n"
        + json.dumps(answered_questions, indent=2)
        + "\n</clarification_answers>",
    ]
    return "\n\n".join(parts)
