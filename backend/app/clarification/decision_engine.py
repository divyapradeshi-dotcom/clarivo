from __future__ import annotations

from dataclasses import dataclass, field

from app.schemas.clarification_models import (
    AmbiguityCategory,
    ClarificationContext,
    ClarificationQuestion,
    ClarificationStatus,
    LLMSemanticAssessment,
    SemanticContext,
)

MAX_CLARIFICATION_QUESTIONS = 2


@dataclass(frozen=True)
class DecisionResult:
    """Deterministic decision outcome for whether clarification is needed."""

    status: ClarificationStatus
    needs_clarification: bool
    questions: list[ClarificationQuestion] = field(default_factory=list)
    unsupported_reason: str | None = None
    reasons: list[str] = field(default_factory=list)


class DecisionEngine:
    """Applies deterministic rules to classify a question as clear, needs_clarification, or unsupported."""

    def decide(
        self,
        *,
        semantic_context: SemanticContext,
        llm_assessment: LLMSemanticAssessment,
        grounded_questions: list[ClarificationQuestion],
        session_context: ClarificationContext | None = None,
    ) -> DecisionResult:
        """Determine final clarification status and cap/filter questions deterministically."""
        # 1. Unsupported check takes highest precedence
        if not llm_assessment.is_supported or semantic_context.unsupported_reasons:
            reason = (
                llm_assessment.unsupported_reason
                or (semantic_context.unsupported_reasons[0] if semantic_context.unsupported_reasons else None)
                or "The requested information cannot be answered using the available database schema."
            )
            return DecisionResult(
                status="unsupported",
                needs_clarification=False,
                questions=[],
                unsupported_reason=reason,
                reasons=["unsupported_request"],
            )

        # 2. Filter out questions that have already been answered in this session
        answered_ids = set(session_context.answered_questions.keys()) if session_context else set()
        answered_categories: set[AmbiguityCategory] = set()
        if session_context:
            for asked in session_context.asked_questions:
                if asked.id in answered_ids and asked.category is not None:
                    answered_categories.add(asked.category)

        filtered_questions: list[ClarificationQuestion] = []
        seen_ids: set[str] = set()
        for q in grounded_questions:
            if q.id in answered_ids or q.id in seen_ids:
                continue
            if q.category is not None and q.category in answered_categories:
                continue
            seen_ids.add(q.id)
            filtered_questions.append(q)
            if len(filtered_questions) >= MAX_CLARIFICATION_QUESTIONS:
                break

        # 3. Decide clear vs needs_clarification
        if filtered_questions:
            reasons = list(dict.fromkeys([*semantic_context.missing_elements, *llm_assessment.missing_elements]))
            return DecisionResult(
                status="needs_clarification",
                needs_clarification=True,
                questions=filtered_questions,
                reasons=reasons,
            )

        return DecisionResult(
            status="clear",
            needs_clarification=False,
            questions=[],
            reasons=[],
        )
