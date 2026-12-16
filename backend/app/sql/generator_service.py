from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.clarification.clarification_service import ClarificationService
from app.config import get_settings
from app.conversation.conversation_service import ConversationService
from app.conversation.slot_manager import SLOT_TO_AMBIGUITY_CATEGORY
from app.intent.analyzer import IntentAnalyzer
from app.llm.base import LLMGenerationConfig, LLMProvider
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMResponseValidationError,
)
from app.llm.factory import get_llm_provider
from app.schemas.conversation_models import ConversationState, MessageOut, SlotData
from app.schemas.schema_models import DatabaseSchema
from app.schemas.sql_models import ResolvedDateRange, SQLGenerationResponse
from app.services.schema_cache import schema_cache
from app.services.schema_formatter import format_schema_for_llm
from app.sql.date_resolver import DateResolver
from app.sql.prompts import SQL_GENERATION_SYSTEM_PROMPT, build_sql_generation_prompt
from app.sql.validator import SQLResponseValidator, SQLValidationError

logger = logging.getLogger(__name__)


class EmptySQLQuestionError(ValueError):
    """Raised when the user question for SQL generation is empty or whitespace-only."""


class SQLGenerationFailedError(RuntimeError):
    """Raised when SQL generation exhausts bounded retries without a valid response."""


def _default_schema_provider(schema_name: str) -> DatabaseSchema:
    return schema_cache.get_schema(schema_name=schema_name)


class SQLGeneratorService:
    """Orchestrates intent check, clarification check, date resolution, prompt building, and bounded SQL generation."""

    def __init__(
        self,
        *,
        provider: LLMProvider | None = None,
        schema_provider: Callable[[str], DatabaseSchema] | None = None,
        intent_analyzer: IntentAnalyzer | None = None,
        clarification_service: ClarificationService | None = None,
        conversation_service: ConversationService | None = None,
        date_resolver: DateResolver | None = None,
        validator: SQLResponseValidator | None = None,
        max_retries: int | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        settings = get_settings()
        self._provider = provider
        self._schema_provider = schema_provider or _default_schema_provider
        self._intent_analyzer = intent_analyzer
        self._clarification_service = clarification_service
        self._conversation_service = conversation_service
        self._date_resolver = date_resolver or DateResolver(timezone=settings.APP_TIMEZONE)
        self._validator = validator or SQLResponseValidator()
        self._max_retries = (
            max_retries if max_retries is not None else settings.SQL_GENERATION_MAX_RETRIES
        )
        self._timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.SQL_GENERATION_TIMEOUT_SECONDS
        )
        self._llm_config = LLMGenerationConfig(
            temperature=0.0,
            timeout_seconds=self._timeout_seconds,
        )

    def _get_provider(self) -> LLMProvider:
        if self._provider is None:
            self._provider = get_llm_provider()
        return self._provider

    def _get_intent_analyzer(self, formatted_schema: str) -> IntentAnalyzer:
        if self._intent_analyzer is not None:
            return self._intent_analyzer
        return IntentAnalyzer(
            provider=self._get_provider(),
            schema_provider=lambda _schema_name: formatted_schema,
            config=self._llm_config,
        )

    def _get_clarification_service(self) -> ClarificationService:
        if self._clarification_service is None:
            self._clarification_service = ClarificationService(
                provider=self._get_provider(),
                config=self._llm_config,
            )
        return self._clarification_service

    def _get_conversation_service(self) -> ConversationService:
        if self._conversation_service is None:
            self._conversation_service = ConversationService()
        return self._conversation_service

    def generate(
        self,
        *,
        question: str,
        schema_name: str = "public",
        conversation_id: uuid.UUID | None = None,
        db: Session | None = None,
        user_id: uuid.UUID | None = None,
        resolved_slots: dict[str, SlotData | Any] | None = None,
        conversation_messages: list[MessageOut] | None = None,
        rewritten_question: str | None = None,
        check_clarification: bool = True,
        now: datetime | date | None = None,
    ) -> SQLGenerationResponse:
        """
        Generate a validated, read-only PostgreSQL query for `question` without executing it.
        """
        if not isinstance(question, str) or not question.strip():
            raise EmptySQLQuestionError("Question must be a non-empty string.")

        original_question = question.strip()
        effective_slots: dict[str, SlotData | Any] = dict(resolved_slots or {})
        effective_messages: list[MessageOut] = list(conversation_messages or [])

        # 1. Load schema metadata
        schema = self._schema_provider(schema_name)
        formatted_schema = format_schema_for_llm(schema)

        # 2. Load conversation context if conversation_id + db are provided
        if conversation_id is not None and db is not None:
            conv_service = self._get_conversation_service()
            history = conv_service.get_conversation_history(
                db,
                conversation_id=conversation_id,
                user_id=user_id,
            )
            if not effective_messages:
                effective_messages = history.messages
            if not effective_slots:
                effective_slots = dict(history.resolved_slots)

            if (
                history.state == ConversationState.NEEDS_CLARIFICATION
                and history.pending_clarification
            ):
                pending_q = history.pending_clarification[0].question
                return SQLGenerationResponse(
                    sql="",
                    explanation="Clarification is still required before generating SQL.",
                    confidence=1.0,
                    requires_clarification=True,
                    clarification_reason=pending_q,
                )

        # 3. Verify intent is sql_query
        intent_analyzer = self._get_intent_analyzer(formatted_schema)
        intent_result = intent_analyzer.analyze(
            original_question,
            schema_name=schema_name,
            schema_context=formatted_schema,
        )
        if intent_result.intent == "unsafe_request":
            return SQLGenerationResponse(
                sql="",
                explanation=intent_result.explanation,
                confidence=intent_result.confidence,
                requires_clarification=True,
                clarification_reason="Unsafe or destructive database request is not permitted.",
            )
        if intent_result.intent != "sql_query":
            return SQLGenerationResponse(
                sql="",
                explanation=intent_result.explanation,
                confidence=intent_result.confidence,
                requires_clarification=True,
                clarification_reason=(
                    f"Request intent '{intent_result.intent}' does not require SQL generation."
                ),
            )

        # 4. Check clarification & unsupported schema references
        effective_rewritten = rewritten_question
        if check_clarification and self._clarification_service is not None:
            clarification_res = self._clarification_service.analyze(
                question=original_question,
                schema_name=schema_name,
            )
            if clarification_res.status == "unsupported":
                reason = (
                    clarification_res.unsupported_reason
                    or "The requested data is not supported by the current database schema."
                )
                return SQLGenerationResponse(
                    sql="",
                    explanation=reason,
                    confidence=1.0,
                    requires_clarification=True,
                    clarification_reason=reason,
                )
            if clarification_res.needs_clarification:
                covered_categories = {
                    SLOT_TO_AMBIGUITY_CATEGORY[k.lower()]
                    for k in effective_slots
                    if k.lower() in SLOT_TO_AMBIGUITY_CATEGORY
                }
                uncovered = [
                    q
                    for q in clarification_res.questions
                    if q.category is None or q.category not in covered_categories
                ]
                if uncovered:
                    return SQLGenerationResponse(
                        sql="",
                        explanation="Clarification is required before generating SQL.",
                        confidence=1.0,
                        requires_clarification=True,
                        clarification_reason=uncovered[0].question,
                    )
            if not effective_rewritten and clarification_res.rewritten_question:
                effective_rewritten = clarification_res.rewritten_question

        # 5. Deterministic date resolution
        resolved_date: ResolvedDateRange | None = self._date_resolver.resolve(
            question=effective_rewritten or original_question,
            schema=schema,
            resolved_slots=effective_slots,
            now=now,
        )
        if resolved_date is not None and resolved_date.requires_clarification:
            return SQLGenerationResponse(
                sql="",
                explanation=resolved_date.clarification_reason
                or "Date column clarification is required.",
                confidence=1.0,
                requires_clarification=True,
                clarification_reason=resolved_date.clarification_reason,
            )

        # 6. Bounded SQL generation + validation retry loop
        provider = self._get_provider()
        validation_feedback: str | None = None
        last_error: Exception | None = None
        total_attempts = 1 + max(0, self._max_retries)

        for attempt in range(total_attempts):
            user_prompt = build_sql_generation_prompt(
                original_question=original_question,
                rewritten_question=effective_rewritten,
                schema=schema,
                formatted_schema=formatted_schema,
                conversation_messages=effective_messages,
                resolved_slots=effective_slots,
                resolved_date=resolved_date,
                validation_feedback=validation_feedback,
            )

            try:
                candidate = provider.generate_structured_output(
                    system_prompt=SQL_GENERATION_SYSTEM_PROMPT,
                    user_prompt=user_prompt,
                    response_model=SQLGenerationResponse,
                    config=self._llm_config,
                )
                self._validator.validate(candidate, schema)
                return candidate
            except (LLMAuthenticationError, LLMConfigurationError):
                # Never retry permanent configuration or authentication errors
                raise
            except (LLMResponseValidationError, SQLValidationError) as exc:
                last_error = exc
                validation_feedback = str(exc)
                logger.warning(
                    "SQL generation validation failed (attempt=%d/%d): %s",
                    attempt + 1,
                    total_attempts,
                    validation_feedback,
                )

        raise SQLGenerationFailedError(
            f"SQL generation failed after {total_attempts} attempt(s): {last_error}"
        )
