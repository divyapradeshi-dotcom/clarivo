from __future__ import annotations

import re
from typing import Any

from app.conversation.prompts import FOLLOWUP_SYSTEM_PROMPT, build_followup_prompt
from app.conversation.slot_manager import SlotManager
from app.intent.analyzer import IntentAnalyzer
from app.llm.base import LLMGenerationConfig, LLMProvider
from app.llm.factory import get_llm_provider
from app.schemas.clarification_models import ClarificationQuestion
from app.schemas.conversation_models import (
    ConversationState,
    FollowUpAnalysisOutput,
    SlotData,
)
from app.schemas.intent_models import IntentAnalysis

_RESET_RE = re.compile(
    r"^\s*(?:start\s+over|new\s+request|new\s+question|reset(?:\s+conversation)?|clear\s+all)\s*[.!?]?\s*$",
    re.IGNORECASE,
)


class FollowUpAnalyzer:
    """Analyzes user messages using intent detection, deterministic rules, and the configured LLM provider."""

    def __init__(
        self,
        *,
        provider: LLMProvider | None = None,
        intent_analyzer: IntentAnalyzer | None = None,
        slot_manager: SlotManager | None = None,
        config: LLMGenerationConfig | None = None,
    ) -> None:
        self._provider = provider
        self._intent_analyzer = intent_analyzer
        self._slot_manager = slot_manager or SlotManager()
        self._config = config or LLMGenerationConfig(temperature=0.0)

    def _get_provider(self) -> LLMProvider:
        if self._provider is None:
            self._provider = get_llm_provider()
        return self._provider

    def _get_intent_analyzer(self) -> IntentAnalyzer:
        if self._intent_analyzer is None:
            self._intent_analyzer = IntentAnalyzer(
                provider=self._get_provider(),
                config=self._config,
            )
        return self._intent_analyzer

    def analyze(
        self,
        *,
        message: str,
        current_state: ConversationState,
        resolved_slots: dict[str, SlotData],
        recent_messages: list[dict[str, str]],
        pending_clarification: list[ClarificationQuestion] | None = None,
        schema_name: str = "public",
        start_new_request: bool = False,
    ) -> tuple[FollowUpAnalysisOutput, IntentAnalysis | None]:
        """
        Classify how `message` relates to the current conversation context.

        Returns `(FollowUpAnalysisOutput, optional IntentAnalysis)`.
        """
        cleaned = message.strip()
        det_slots, cleared_slots = self._slot_manager.extract_deterministic_slots(cleaned)

        # 1. Explicit reset / start_new_request flag
        if start_new_request or _RESET_RE.match(cleaned):
            if _RESET_RE.match(cleaned):
                return (
                    FollowUpAnalysisOutput(
                        follow_up_type="reset",
                        is_new_unrelated_request=True,
                        extracted_slots={},
                        cleared_slots=list(resolved_slots.keys()),
                        rewritten_standalone_question=cleaned,
                        explanation="User explicitly requested to reset or start a new request.",
                    ),
                    None,
                )

        # 2. If clarification is pending, check if this is a direct clarification answer
        if current_state == ConversationState.NEEDS_CLARIFICATION and pending_clarification and not start_new_request:
            # First check intent in case user asked a totally unrelated general question
            intent = self._get_intent_analyzer().analyze(
                question=cleaned,
                schema_name=schema_name,
            )
            if intent.intent == "general_conversation" and not self._looks_like_clarification_answer(
                cleaned, pending_clarification
            ):
                return (
                    FollowUpAnalysisOutput(
                        follow_up_type="new_unrelated_question",
                        is_new_unrelated_request=True,
                        extracted_slots={},
                        cleared_slots=[],
                        rewritten_standalone_question=cleaned,
                        explanation="User asked an unrelated general conversation question.",
                    ),
                    intent,
                )

            return (
                FollowUpAnalysisOutput(
                    follow_up_type="clarification_answer",
                    is_new_unrelated_request=False,
                    extracted_slots=det_slots,
                    cleared_slots=cleared_slots,
                    rewritten_standalone_question=cleaned,
                    explanation="Mapped user message to pending clarification question.",
                ),
                intent,
            )

        # 3. Initial request (no prior slots and no prior user query) or explicit new request
        if start_new_request or not resolved_slots and not recent_messages:
            intent = self._get_intent_analyzer().analyze(
                question=cleaned,
                schema_name=schema_name,
            )
            is_unrelated = intent.intent in ("general_conversation", "unsafe_request")
            return (
                FollowUpAnalysisOutput(
                    follow_up_type="new_unrelated_question" if is_unrelated else "initial_request",
                    is_new_unrelated_request=is_unrelated,
                    extracted_slots={} if is_unrelated else det_slots,
                    cleared_slots=cleared_slots,
                    rewritten_standalone_question=cleaned,
                    explanation=intent.explanation,
                ),
                intent,
            )

        # 4. Follow-up with existing context: run IntentAnalyzer first for unrelated/unsafe detection
        intent = self._get_intent_analyzer().analyze(
            question=cleaned,
            schema_name=schema_name,
        )
        if intent.intent in ("general_conversation", "unsafe_request") and not self._has_followup_cues(
            cleaned, det_slots, cleared_slots
        ):
            return (
                FollowUpAnalysisOutput(
                    follow_up_type="new_unrelated_question",
                    is_new_unrelated_request=True,
                    extracted_slots={},
                    cleared_slots=[],
                    rewritten_standalone_question=cleaned,
                    explanation=intent.explanation,
                ),
                intent,
            )

        # 5. Use structured LLM output to interpret follow-up semantics & pronouns
        prompt = build_followup_prompt(
            message=cleaned,
            resolved_slots_text=self._slot_manager.format_slots_for_context(resolved_slots),
            recent_messages=recent_messages,
            pending_clarification=[q.model_dump() for q in pending_clarification]
            if pending_clarification
            else None,
        )
        llm_output = self._get_provider().generate_structured_output(
            system_prompt=FOLLOWUP_SYSTEM_PROMPT,
            user_prompt=prompt,
            response_model=FollowUpAnalysisOutput,
            config=self._config,
        )

        # Deterministically merge any regex-extracted slots & cleared slots
        merged_slots: dict[str, Any] = dict(llm_output.extracted_slots)
        for k, v in det_slots.items():
            merged_slots.setdefault(k, v)
        merged_cleared = list(dict.fromkeys([*llm_output.cleared_slots, *cleared_slots]))

        return (
            FollowUpAnalysisOutput(
                follow_up_type=llm_output.follow_up_type,
                is_new_unrelated_request=llm_output.is_new_unrelated_request,
                extracted_slots=merged_slots,
                cleared_slots=merged_cleared,
                rewritten_standalone_question=llm_output.rewritten_standalone_question,
                explanation=llm_output.explanation,
            ),
            intent,
        )

    @staticmethod
    def _looks_like_clarification_answer(
        text: str,
        pending: list[ClarificationQuestion],
    ) -> bool:
        lower = text.lower().strip()
        for q in pending:
            for opt in q.options:
                if opt.lower().strip() == lower or lower in opt.lower() or opt.lower() in lower:
                    return True
        # Short direct phrases (<= 6 words) without question marks are usually answers
        if "?" not in lower and len(lower.split()) <= 6:
            return True
        return False

    @staticmethod
    def _has_followup_cues(
        text: str,
        det_slots: dict[str, Any],
        cleared_slots: list[str],
    ) -> bool:
        if det_slots or cleared_slots:
            return True
        return bool(
            re.search(
                r"\b(it|that|those|same|also|instead|only|month-wise|year-wise|day-wise|what about|how about|sort|top|limit)\b",
                text,
                re.IGNORECASE,
            )
        )
