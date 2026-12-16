from __future__ import annotations

from app.clarification.prompts import (
    QUESTION_REWRITE_SYSTEM_PROMPT,
    build_question_rewrite_prompt,
)
from app.llm.base import LLMGenerationConfig, LLMProvider
from app.schemas.clarification_models import (
    LLMRewriteOutput,
    SemanticMapping,
)


class QuestionRewriter:
    """Combines original question, semantic mappings, and user answers into an unambiguous question."""

    def __init__(
        self,
        provider: LLMProvider,
        config: LLMGenerationConfig | None = None,
    ) -> None:
        self._provider = provider
        self._config = config or LLMGenerationConfig(temperature=0.0)

    def rewrite(
        self,
        *,
        original_question: str,
        formatted_schema: str,
        semantic_mappings: list[SemanticMapping],
        answered_questions: dict[str, str],
    ) -> LLMRewriteOutput:
        """Rewrite the original question incorporating all clarification answers."""
        user_prompt = build_question_rewrite_prompt(
            original_question=original_question,
            formatted_schema=formatted_schema,
            semantic_mappings=semantic_mappings,
            answered_questions=answered_questions,
        )
        return self._provider.generate_structured_output(
            system_prompt=QUESTION_REWRITE_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_model=LLMRewriteOutput,
            config=self._config,
        )
