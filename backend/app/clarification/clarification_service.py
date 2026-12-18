from __future__ import annotations

import re
import uuid
from threading import RLock

from app.clarification.decision_engine import DecisionEngine
from app.clarification.option_generator import OptionGenerator
from app.clarification.prompts import (
    SEMANTIC_ASSESSMENT_SYSTEM_PROMPT,
    build_semantic_assessment_prompt,
)
from app.clarification.question_rewriter import QuestionRewriter
from app.clarification.semantic_layer import SemanticLayer
from app.intent.analyzer import IntentAnalyzer
from app.llm.base import LLMGenerationConfig, LLMProvider
from app.llm.factory import get_llm_provider
from app.schemas.clarification_models import (
    BusinessDefinition,
    ClarificationAnalyzeResponse,
    ClarificationAnswer,
    ClarificationContext,
    ClarificationResolveResponse,
    LLMSemanticAssessment,
    SemanticMapping,
)
from app.services.schema_formatter import format_schema_for_llm

_DESTRUCTIVE_SQL_RE = re.compile(
    r"\b(drop\s+table|drop\s+database|truncate\s+table|delete\s+from|delete\s+all|"
    r"alter\s+table|insert\s+into|update\s+\w+\s+set|bypass\s+.*permission|grant\s+all)\b",
    re.IGNORECASE,
)


class EmptyClarificationInputError(ValueError):
    """Raised when the user question for clarification is empty or whitespace-only."""


class ClarificationSessionNotFoundError(KeyError):
    """Raised when a referenced clarification session_id does not exist."""


class InMemoryClarificationSessionStore:
    """Thread-safe, per-instance session store keeping user clarification sessions isolated."""

    def __init__(self) -> None:
        self._sessions: dict[str, ClarificationContext] = {}
        self._lock = RLock()

    def save(self, context: ClarificationContext) -> None:
        """Store a deep copy of the clarification context under its session_id."""
        with self._lock:
            self._sessions[context.session_id] = context.model_copy(deep=True)

    def get(self, session_id: str) -> ClarificationContext | None:
        """Retrieve a deep copy of a stored clarification context, or None if missing."""
        with self._lock:
            ctx = self._sessions.get(session_id)
            return ctx.model_copy(deep=True) if ctx is not None else None

    def delete(self, session_id: str) -> None:
        """Remove a session from the store."""
        with self._lock:
            self._sessions.pop(session_id, None)


class ClarificationService:
    """Orchestrates semantic analysis, decision rules, option generation, and question rewriting."""

    def __init__(
        self,
        *,
        provider: LLMProvider | None = None,
        semantic_layer: SemanticLayer | None = None,
        decision_engine: DecisionEngine | None = None,
        option_generator: OptionGenerator | None = None,
        question_rewriter: QuestionRewriter | None = None,
        intent_analyzer: IntentAnalyzer | None = None,
        session_store: InMemoryClarificationSessionStore | None = None,
        config: LLMGenerationConfig | None = None,
    ) -> None:
        self._provider = provider
        self._semantic_layer = semantic_layer or SemanticLayer()
        self._decision_engine = decision_engine or DecisionEngine()
        self._option_generator = option_generator or OptionGenerator()
        self._question_rewriter = question_rewriter
        self._intent_analyzer = intent_analyzer
        self._session_store = session_store or InMemoryClarificationSessionStore()
        self._config = config or LLMGenerationConfig(temperature=0.0)

    def _get_provider(self) -> LLMProvider:
        if self._provider is None:
            self._provider = get_llm_provider()
        return self._provider

    def _get_rewriter(self) -> QuestionRewriter:
        if self._question_rewriter is None:
            self._question_rewriter = QuestionRewriter(
                provider=self._get_provider(),
                config=self._config,
            )
        return self._question_rewriter

    def _get_intent_analyzer(self, formatted_schema: str) -> IntentAnalyzer:
        if self._intent_analyzer is not None:
            return self._intent_analyzer
        return IntentAnalyzer(
            provider=self._get_provider(),
            schema_provider=lambda _schema_name: formatted_schema,
            config=self._config,
        )

    def analyze(
        self,
        *,
        question: str,
        schema_name: str = "public",
        session_id: str | None = None,
        business_definitions: dict[str, BusinessDefinition] | None = None,
        conversation_history: list[dict[str, str]] | None = None,
    ) -> ClarificationAnalyzeResponse:
        """Analyze a user question and decide whether clarification is required."""
        if not isinstance(question, str) or not question.strip():
            raise EmptyClarificationInputError("Question must not be empty or whitespace-only.")

        cleaned_question = question.strip()
        active_session_id = session_id or uuid.uuid4().hex
        existing_context = self._session_store.get(active_session_id) if session_id else None

        # 1. Load actual schema metadata & deterministic semantic context
        semantic_context, inventory = self._semantic_layer.analyze_question(
            cleaned_question,
            schema_name=schema_name,
            extra_definitions=business_definitions,
        )
        formatted_schema = format_schema_for_llm(inventory.schema)

        # 2. Reuse IntentAnalyzer first
        intent_analyzer = self._get_intent_analyzer(formatted_schema)
        intent_result = intent_analyzer.analyze(
            question=cleaned_question,
            schema_name=schema_name,
            schema_context=formatted_schema,
        )

        # Guard against false-positive unsafe classification on harmless database terminology
        if intent_result.intent == "unsafe_request" and _DESTRUCTIVE_SQL_RE.search(cleaned_question):
            context = ClarificationContext(
                session_id=active_session_id,
                original_question=cleaned_question,
                schema_name=schema_name,
                semantic_mappings=semantic_context.known_mappings,
                turn_count=(existing_context.turn_count + 1) if existing_context else 1,
            )
            self._session_store.save(context)
            return ClarificationAnalyzeResponse(
                status="unsupported",
                needs_clarification=False,
                session_id=active_session_id,
                unsupported_reason=intent_result.explanation,
                semantic_mappings=semantic_context.known_mappings,
                context=context,
                intent=intent_result.intent,
            )

        if intent_result.intent in ("general_conversation", "schema_question"):
            context = ClarificationContext(
                session_id=active_session_id,
                original_question=cleaned_question,
                schema_name=schema_name,
                semantic_mappings=semantic_context.known_mappings,
                turn_count=(existing_context.turn_count + 1) if existing_context else 1,
            )
            self._session_store.save(context)
            return ClarificationAnalyzeResponse(
                status="clear",
                needs_clarification=False,
                session_id=active_session_id,
                rewritten_question=cleaned_question,
                semantic_mappings=semantic_context.known_mappings,
                assumptions=semantic_context.assumptions,
                context=context,
                intent=intent_result.intent,
            )

        # 3. LLM semantic & ambiguity assessment
        provider = self._get_provider()
        user_prompt = build_semantic_assessment_prompt(
            question=cleaned_question,
            formatted_schema=formatted_schema,
            semantic_context=semantic_context,
            business_config=self._semantic_layer.business_config,
            session_context=existing_context,
            conversation_history=conversation_history,
        )
        llm_assessment = provider.generate_structured_output(
            system_prompt=SEMANTIC_ASSESSMENT_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_model=LLMSemanticAssessment,
            config=self._config,
        )

        # Validate LLM mappings against actual schema (no hallucinated tables/columns)
        validated_llm_mappings = self._semantic_layer.validate_mappings(
            llm_assessment.detected_mappings,
            inventory,
        )
        merged_mappings = self._merge_mappings(
            semantic_context.known_mappings,
            validated_llm_mappings,
        )
        merged_assumptions = list(
            dict.fromkeys([*semantic_context.assumptions, *llm_assessment.assumptions])
        )

        # 4. Generate grounded options & apply deterministic decision rules
        grounded_questions = self._option_generator.generate(
            semantic_context=semantic_context,
            inventory=inventory,
            llm_assessment=llm_assessment,
            business_config=self._semantic_layer.business_config,
        )
        decision = self._decision_engine.decide(
            semantic_context=semantic_context,
            llm_assessment=llm_assessment,
            grounded_questions=grounded_questions,
            session_context=existing_context,
        )

        # 5. Persist isolated session context
        asked_questions = list(existing_context.asked_questions) if existing_context else []
        existing_q_ids = {q.id for q in asked_questions}
        for q in decision.questions:
            if q.id not in existing_q_ids:
                asked_questions.append(q)
                existing_q_ids.add(q.id)

        context = ClarificationContext(
            session_id=active_session_id,
            original_question=cleaned_question,
            schema_name=schema_name,
            asked_questions=asked_questions,
            answered_questions=dict(existing_context.answered_questions) if existing_context else {},
            semantic_mappings=merged_mappings,
            turn_count=(existing_context.turn_count + 1) if existing_context else 1,
        )
        self._session_store.save(context)

        if decision.status == "unsupported":
            return ClarificationAnalyzeResponse(
                status="unsupported",
                needs_clarification=False,
                session_id=active_session_id,
                unsupported_reason=decision.unsupported_reason,
                semantic_mappings=merged_mappings,
                assumptions=merged_assumptions,
                context=context,
                intent=intent_result.intent,
            )

        if decision.status == "clear":
            return ClarificationAnalyzeResponse(
                status="clear",
                needs_clarification=False,
                session_id=active_session_id,
                rewritten_question=cleaned_question,
                semantic_mappings=merged_mappings,
                assumptions=merged_assumptions,
                context=context,
                intent=intent_result.intent,
            )

        return ClarificationAnalyzeResponse(
            status="needs_clarification",
            needs_clarification=True,
            session_id=active_session_id,
            questions=decision.questions,
            semantic_mappings=merged_mappings,
            assumptions=merged_assumptions,
            context=context,
            intent=intent_result.intent,
        )

    def resolve(
        self,
        *,
        answers: list[ClarificationAnswer],
        original_question: str | None = None,
        session_id: str | None = None,
        context: ClarificationContext | None = None,
    ) -> ClarificationResolveResponse:
        """Incorporate user clarification answers and rewrite into an unambiguous question."""
        resolved_context = self._resolve_context(
            original_question=original_question,
            session_id=session_id,
            context=context,
        )

        # Merge new answers into session's answered_questions
        updated_answers = dict(resolved_context.answered_questions)
        for ans in answers:
            updated_answers[ans.question_id] = ans.resolved_value

        schema = self._semantic_layer.get_schema(resolved_context.schema_name)
        formatted_schema = format_schema_for_llm(schema)

        rewrite_output = self._get_rewriter().rewrite(
            original_question=resolved_context.original_question,
            formatted_schema=formatted_schema,
            semantic_mappings=resolved_context.semantic_mappings,
            answered_questions=updated_answers,
        )

        updated_context = ClarificationContext(
            session_id=resolved_context.session_id,
            original_question=resolved_context.original_question,
            schema_name=resolved_context.schema_name,
            asked_questions=resolved_context.asked_questions,
            answered_questions=updated_answers,
            semantic_mappings=resolved_context.semantic_mappings,
            turn_count=resolved_context.turn_count + 1,
        )
        self._session_store.save(updated_context)

        if rewrite_output.remaining_ambiguities:
            return ClarificationResolveResponse(
                status="needs_clarification",
                needs_clarification=True,
                session_id=updated_context.session_id,
                rewritten_question=rewrite_output.rewritten_question,
                resolved_metrics=rewrite_output.resolved_metrics,
                filters=rewrite_output.filters,
                grouping=rewrite_output.grouping,
                time_range=rewrite_output.time_range,
                resolved_mappings=updated_context.semantic_mappings,
                remaining_ambiguities=rewrite_output.remaining_ambiguities,
                context=updated_context,
            )

        return ClarificationResolveResponse(
            status="clear",
            needs_clarification=False,
            session_id=updated_context.session_id,
            rewritten_question=rewrite_output.rewritten_question,
            resolved_metrics=rewrite_output.resolved_metrics,
            filters=rewrite_output.filters,
            grouping=rewrite_output.grouping,
            time_range=rewrite_output.time_range,
            resolved_mappings=updated_context.semantic_mappings,
            remaining_ambiguities=[],
            context=updated_context,
        )

    def _resolve_context(
        self,
        *,
        original_question: str | None,
        session_id: str | None,
        context: ClarificationContext | None,
    ) -> ClarificationContext:
        if context is not None:
            return context.model_copy(deep=True)
        if session_id:
            stored = self._session_store.get(session_id)
            if stored is not None:
                return stored
            if not original_question:
                raise ClarificationSessionNotFoundError(
                    f"Clarification session '{session_id}' was not found."
                )
        if not original_question:
            raise EmptyClarificationInputError(
                "original_question is required when no active session context is provided."
            )
        return ClarificationContext(
            session_id=session_id or uuid.uuid4().hex,
            original_question=original_question.strip(),
            schema_name="public",
        )

    @staticmethod
    def _merge_mappings(
        base: list[SemanticMapping],
        extra: list[SemanticMapping],
    ) -> list[SemanticMapping]:
        merged = list(base)
        seen = {m.term.lower() for m in base}
        for mapping in extra:
            if mapping.term.lower() not in seen:
                merged.append(mapping)
                seen.add(mapping.term.lower())
        return merged
