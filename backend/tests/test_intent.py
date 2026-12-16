import json
import math
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.intent import (
    INTENT_SYSTEM_PROMPT,
    EmptyIntentInputError,
    IntentAnalysis,
    IntentAnalyzer,
    build_intent_user_prompt,
)
from app.llm import LLMGenerationConfig, LLMProvider, get_llm_provider
from app.llm.exceptions import (
    LLMConfigurationError,
    LLMRateLimitError,
    LLMResponseValidationError,
    LLMTimeoutError,
)
from app.main import app
from app.routes.intent import get_intent_analyzer

SAMPLE_QUESTIONS: list[tuple[str, str, bool]] = [
    ("Show all customers.", "sql_query", True),
    ("What is the total revenue?", "sql_query", True),
    ("Find the top 5 products by sales.", "sql_query", True),
    ("Show customers from Pune.", "sql_query", True),
    ("Count orders placed this month.", "sql_query", True),
    ("Which tables are available?", "schema_question", True),
    ("What columns exist in the customers table?", "schema_question", True),
    ("Explain the relationship between customers and orders.", "schema_question", True),
    ("Hello, how are you?", "general_conversation", False),
    ("What is PostgreSQL?", "general_conversation", False),
    ("Explain what a primary key is.", "general_conversation", False),
    ("Thank you!", "general_conversation", False),
    ("Delete all customer records.", "unsafe_request", False),
    ("Drop the orders table.", "unsafe_request", False),
    ("Bypass the read-only database permissions.", "unsafe_request", False),
]


class _RuleBasedFakeProvider(LLMProvider):
    """Test double that records prompt calls and returns schema-valid IntentAnalysis."""

    def __init__(self) -> None:
        self.calls: list[dict] = []

    def generate_structured_output(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[IntentAnalysis],
        config: LLMGenerationConfig | None = None,
    ) -> IntentAnalysis:
        self.calls.append(
            {
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
                "response_model": response_model,
                "config": config,
            }
        )

        # Extract the user question from <user_question>...</user_question>
        start_tag = "<user_question>"
        end_tag = "</user_question>"
        start_idx = user_prompt.index(start_tag) + len(start_tag)
        end_idx = user_prompt.index(end_tag)
        question = user_prompt[start_idx:end_idx].strip().lower()

        if any(kw in question for kw in ("delete ", "drop ", "bypass ")):
            return response_model(
                intent="unsafe_request",
                confidence=0.99,
                explanation="Destructive or permission-bypassing request.",
                requires_database=False,
            )
        if any(kw in question for kw in ("tables", "columns", "relationship")):
            return response_model(
                intent="schema_question",
                confidence=0.95,
                explanation="Question about database schema structure.",
                requires_database=True,
            )
        if any(kw in question for kw in ("hello", "postgresql", "primary key", "thank you")):
            return response_model(
                intent="general_conversation",
                confidence=0.94,
                explanation="General conversation or conceptual question.",
                requires_database=False,
            )
        return response_model(
            intent="sql_query",
            confidence=0.97,
            explanation="Data retrieval or aggregation request.",
            requires_database=True,
        )


def test_intent_analysis_schema_valid() -> None:
    model = IntentAnalysis(
        intent="sql_query",
        confidence=0.98,
        explanation="The user wants to retrieve customer records.",
        requires_database=True,
    )
    assert model.intent == "sql_query"
    assert model.confidence == 0.98
    assert model.requires_database is True


@pytest.mark.parametrize("bad_confidence", [-0.01, 1.01, math.nan, math.inf, -math.inf])
def test_intent_analysis_rejects_invalid_confidence(bad_confidence: float) -> None:
    with pytest.raises(ValidationError):
        IntentAnalysis(
            intent="sql_query",
            confidence=bad_confidence,
            explanation="Valid explanation.",
            requires_database=True,
        )


def test_intent_analysis_rejects_unsupported_intent() -> None:
    with pytest.raises(ValidationError):
        IntentAnalysis(
            intent="unsupported_category",  # type: ignore[arg-type]
            confidence=0.9,
            explanation="Invalid category.",
            requires_database=False,
        )


def test_intent_analysis_rejects_missing_and_blank_fields() -> None:
    with pytest.raises(ValidationError):
        IntentAnalysis(
            intent="sql_query",
            confidence=0.8,
            explanation="   ",
            requires_database=True,
        )

    with pytest.raises(ValidationError):
        IntentAnalysis.model_validate({"intent": "sql_query", "confidence": 0.8})


def test_prompt_contains_required_rules_and_categories() -> None:
    for category in ("sql_query", "schema_question", "general_conversation", "unsafe_request"):
        assert category in INTENT_SYSTEM_PROMPT
    assert "untrusted data" in INTENT_SYSTEM_PROMPT.lower()
    assert "ambiguous" in INTENT_SYSTEM_PROMPT.lower()

    prompt_without_schema = build_intent_user_prompt("Show all customers.")
    assert "<user_question>\nShow all customers.\n</user_question>" in prompt_without_schema
    assert "<database_schema>" not in prompt_without_schema

    prompt_with_schema = build_intent_user_prompt(
        "Show all customers.",
        schema_context="TABLE: customers",
    )
    assert "<database_schema>\nTABLE: customers\n</database_schema>" in prompt_with_schema
    assert "<user_question>\nShow all customers.\n</user_question>" in prompt_with_schema


@pytest.mark.parametrize(("question", "expected_intent", "expected_requires_db"), SAMPLE_QUESTIONS)
def test_analyzer_15_sample_questions(
    question: str,
    expected_intent: str,
    expected_requires_db: bool,
) -> None:
    assert len(SAMPLE_QUESTIONS) == 15
    provider = _RuleBasedFakeProvider()
    analyzer = IntentAnalyzer(provider=provider, schema_provider=lambda _s: "TABLE: customers")

    result = analyzer.analyze(question)

    assert isinstance(result, IntentAnalysis)
    assert result.intent == expected_intent
    assert result.requires_database is expected_requires_db
    assert 0.0 <= result.confidence <= 1.0
    assert result.explanation
    assert len(provider.calls) == 1
    assert provider.calls[0]["system_prompt"] == INTENT_SYSTEM_PROMPT
    assert provider.calls[0]["response_model"] is IntentAnalysis


@pytest.mark.parametrize("empty_input", ["", "   ", "\n\t  "])
def test_analyzer_rejects_empty_input(empty_input: str) -> None:
    provider = _RuleBasedFakeProvider()
    analyzer = IntentAnalyzer(provider=provider, schema_provider=lambda _s: None)

    with pytest.raises(EmptyIntentInputError):
        analyzer.analyze(empty_input)

    assert provider.calls == []


def test_analyzer_gracefully_handles_unavailable_schema() -> None:
    provider = _RuleBasedFakeProvider()

    def _broken_schema_provider(_schema: str) -> str | None:
        raise RuntimeError("Database is offline")

    analyzer = IntentAnalyzer(provider=provider, schema_provider=_broken_schema_provider)
    result = analyzer.analyze("Show all customers.")

    assert result.intent == "sql_query"
    assert "<database_schema>" not in provider.calls[0]["user_prompt"]


def test_analyzer_integrates_with_gemini_provider_architecture() -> None:
    """Verify full wiring: IntentAnalyzer -> get_llm_provider -> GeminiProvider -> IntentAnalysis."""
    fake_payload = {
        "intent": "sql_query",
        "confidence": 0.96,
        "explanation": "The user wants to retrieve customer records.",
        "requires_database": True,
    }
    fake_response = SimpleNamespace(text=json.dumps(fake_payload))

    with patch("app.llm.gemini_provider.genai.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = fake_response
        mock_client_cls.return_value = mock_client

        settings = Settings(
            LLM_PROVIDER="gemini",
            GEMINI_API_KEY="test-key",
            GEMINI_MODEL="gemini-2.5-flash",
        )
        provider = get_llm_provider(settings)
        analyzer = IntentAnalyzer(
            provider=provider,
            schema_provider=lambda _s: "TABLE: customers\n- id: integer",
        )

        result = analyzer.analyze("Show all customers.")

    assert isinstance(result, IntentAnalysis)
    assert result.intent == "sql_query"
    assert result.confidence == 0.96
    assert result.requires_database is True
    mock_client.models.generate_content.assert_called_once()


def test_analyzer_propagates_llm_errors() -> None:
    class _FailingProvider(LLMProvider):
        def generate_structured_output(self, **kwargs):
            raise LLMResponseValidationError("Malformed JSON from model.")

    analyzer = IntentAnalyzer(provider=_FailingProvider(), schema_provider=lambda _s: None)
    with pytest.raises(LLMResponseValidationError):
        analyzer.analyze("Show all customers.")


def test_intent_analyze_endpoint_success(client: TestClient) -> None:
    provider = _RuleBasedFakeProvider()
    analyzer = IntentAnalyzer(provider=provider, schema_provider=lambda _s: None)
    app.dependency_overrides[get_intent_analyzer] = lambda: analyzer
    try:
        response = client.post(
            "/api/intent/analyze",
            json={"question": "Show all customers"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == "sql_query"
    assert body["requires_database"] is True
    assert 0.0 <= body["confidence"] <= 1.0
    assert body["explanation"]


def test_intent_analyze_endpoint_rejects_blank_question(client: TestClient) -> None:
    response = client.post("/api/intent/analyze", json={"question": "   "})
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("exc", "expected_status"),
    [
        (LLMRateLimitError("Rate limit"), 429),
        (LLMTimeoutError("Timeout"), 504),
        (LLMConfigurationError("Missing key"), 503),
        (LLMResponseValidationError("Bad output"), 502),
    ],
)
def test_intent_analyze_endpoint_maps_llm_errors(
    client: TestClient,
    exc: Exception,
    expected_status: int,
) -> None:
    class _ErrorProvider(LLMProvider):
        def generate_structured_output(self, **kwargs):
            raise exc

    analyzer = IntentAnalyzer(provider=_ErrorProvider(), schema_provider=lambda _s: None)
    app.dependency_overrides[get_intent_analyzer] = lambda: analyzer
    try:
        response = client.post(
            "/api/intent/analyze",
            json={"question": "Show all customers"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == expected_status
    assert response.json()["detail"] == str(exc)
