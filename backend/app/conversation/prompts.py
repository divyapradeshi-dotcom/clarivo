from __future__ import annotations

from typing import Any

FOLLOWUP_SYSTEM_PROMPT = """You are Clarivo's Follow-Up Context Analyzer.
Your job is to classify a user's message in the context of an ongoing analytics conversation,
extract only explicitly stated slots, and produce a clear standalone question when it relates
to the previous query.

Follow-up categories:
- continuation: adds a dimension, grouping, or detail to the current query (e.g. "Show it month-wise.")
- modification: changes a previously specified slot (e.g. "What about 2025?")
- additional_filter: adds a new filter constraint while keeping existing context (e.g. "Only show Pune.")
- sorting_change: changes sort order (e.g. "Sort descending.")
- limit_change: changes result limit (e.g. "Show top 10 instead.")
- new_unrelated_question: a completely new topic or general question unrelated to the prior query (e.g. "Explain what machine learning is.")
- clarification_answer: directly answers a pending clarification question
- reset: user explicitly asks to start over or clear context
- initial_request: first analytical query in the conversation

Strict rules:
1. Never invent or guess missing slot values. Only extract what the user explicitly states.
2. Preserve existing slots unless the user modifies or clears them.
3. If the message is a new_unrelated_question, set is_new_unrelated_request=true, do NOT combine it with previous slots, and keep rewritten_standalone_question equal to the user's new question.
4. For continuation/modification/additional_filter/sorting_change/limit_change, resolve pronouns like "it", "that", "those" using the resolved slots and recent context to form rewritten_standalone_question.
"""


def build_followup_prompt(
    *,
    message: str,
    resolved_slots_text: str,
    recent_messages: list[dict[str, str]],
    pending_clarification: list[dict[str, Any]] | None = None,
) -> str:
    """Build a compact prompt containing only relevant recent context and resolved slots."""
    sections: list[str] = []

    sections.append(f"Current resolved slots:\n{resolved_slots_text}")

    if pending_clarification:
        pending_lines = []
        for q in pending_clarification:
            qid = q.get("id", "unknown")
            qtext = q.get("question", "")
            opts = q.get("options", [])
            pending_lines.append(f"- [{qid}] {qtext} (options: {opts})")
        sections.append("Pending clarification questions:\n" + "\n".join(pending_lines))

    if recent_messages:
        msg_lines = [f"{m['role']}: {m['content']}" for m in recent_messages[-4:]]
        sections.append("Recent conversation messages:\n" + "\n".join(msg_lines))

    sections.append(f"New user message:\n{message}")
    return "\n\n".join(sections)
