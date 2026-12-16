import os

import pytest
from dotenv import load_dotenv

from app.config import PROJECT_ROOT, get_settings
from app.intent import IntentAnalysis, IntentAnalyzer
from app.llm import GeminiProvider


@pytest.mark.integration
@pytest.mark.parametrize(
    ("question", "expected_intent"),
    [
        ("Show all customers.", "sql_query"),
        ("Which tables are available?", "schema_question"),
        ("What is PostgreSQL?", "general_conversation"),
        ("Drop the orders table.", "unsafe_request"),
    ],
)
def test_intent_analyzer_real_gemini(question: str, expected_intent: str) -> None:
    """Explicitly triggered integration test calling the real Gemini API."""
    load_dotenv(PROJECT_ROOT / ".env", override=True)
    get_settings.cache_clear()
    settings = get_settings()
    api_key = os.getenv("GEMINI_API_KEY") or settings.GEMINI_API_KEY
    if not api_key or api_key == "your_gemini_api_key":
        pytest.fail("GEMINI_API_KEY must be set in the environment or .env to run the real integration test.")

    model = os.getenv("GEMINI_MODEL") or settings.GEMINI_MODEL
    provider = GeminiProvider(
        api_key=api_key,
        model=model,
        timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
        max_retries=settings.LLM_MAX_RETRIES,
    )
    analyzer = IntentAnalyzer(provider=provider, schema_provider=lambda _s: None)

    result = analyzer.analyze(question)

    assert isinstance(result, IntentAnalysis)
    assert result.intent == expected_intent
    assert 0.0 <= result.confidence <= 1.0
    assert result.explanation
