import logging
from collections.abc import Callable

from app.intent.prompts import INTENT_SYSTEM_PROMPT, build_intent_user_prompt
from app.llm.base import LLMGenerationConfig, LLMProvider
from app.llm.factory import get_llm_provider
from app.schemas.intent_models import IntentAnalysis
from app.services.schema_cache import schema_cache

logger = logging.getLogger(__name__)


class EmptyIntentInputError(ValueError):
    """Raised when the user question for intent analysis is empty or whitespace-only."""


def _default_schema_provider(schema_name: str) -> str | None:
    """Best-effort lookup of formatted schema text; returns None if DB is unavailable."""
    try:
        entry = schema_cache.get_formatted_schema(schema_name=schema_name)
        return entry.formatted
    except Exception as exc:
        logger.debug(
            "Optional schema context unavailable for schema '%s': %s",
            schema_name,
            exc,
        )
        return None


class IntentAnalyzer:
    """Classifies natural-language user questions into Clarivo intent categories."""

    def __init__(
        self,
        provider: LLMProvider | None = None,
        schema_provider: Callable[[str], str | None] | None = None,
        config: LLMGenerationConfig | None = None,
    ) -> None:
        self._provider = provider
        self._schema_provider = schema_provider if schema_provider is not None else _default_schema_provider
        self._config = config or LLMGenerationConfig(temperature=0.0)

    def _get_provider(self) -> LLMProvider:
        if self._provider is None:
            self._provider = get_llm_provider()
        return self._provider

    def _resolve_schema_context(
        self,
        *,
        schema_name: str,
        schema_context: str | None,
    ) -> str | None:
        if schema_context is not None:
            stripped = schema_context.strip()
            return stripped if stripped else None
        if self._schema_provider is None:
            return None
        try:
            resolved = self._schema_provider(schema_name)
        except Exception as exc:
            logger.debug("Schema provider failed for '%s': %s", schema_name, exc)
            return None
        if resolved is None:
            return None
        stripped = resolved.strip()
        return stripped if stripped else None

    def analyze(
        self,
        question: str,
        *,
        schema_name: str = "public",
        schema_context: str | None = None,
    ) -> IntentAnalysis:
        """Analyze a user's natural-language question and return a validated IntentAnalysis."""
        if not isinstance(question, str) or not question.strip():
            raise EmptyIntentInputError("Question must be a non-empty string.")

        resolved_schema = self._resolve_schema_context(
            schema_name=schema_name,
            schema_context=schema_context,
        )
        user_prompt = build_intent_user_prompt(
            question=question,
            schema_context=resolved_schema,
        )

        provider = self._get_provider()
        return provider.generate_structured_output(
            system_prompt=INTENT_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_model=IntentAnalysis,
            config=self._config,
        )
