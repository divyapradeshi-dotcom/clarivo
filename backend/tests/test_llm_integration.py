import os

import pytest
from dotenv import load_dotenv

from app.config import PROJECT_ROOT, get_settings
from app.llm import GeminiProvider, LLMGenerationConfig
from app.schemas.llm_models import TextToSQLResponse


@pytest.mark.integration
def test_gemini_real_structured_output() -> None:
    """Explicitly triggered integration test that calls the real Gemini API once."""
    load_dotenv(PROJECT_ROOT / ".env")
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

    result = provider.generate_structured_output(
        system_prompt=(
            "You are a PostgreSQL Text-to-SQL assistant. "
            "Given a schema and question, return a valid JSON object matching the schema. "
            "Do not execute SQL."
        ),
        user_prompt=(
            "Schema: orders(order_id INT, customer_id INT, total_amount NUMERIC, order_date DATE).\n"
            "Question: How many orders are in the orders table?"
        ),
        response_model=TextToSQLResponse,
        config=LLMGenerationConfig(temperature=0.0),
    )

    assert isinstance(result, TextToSQLResponse)
    assert result.intent
    assert result.explanation
    assert 0.0 <= result.confidence <= 1.0
    print(f"\nValidated Gemini TextToSQLResponse: {result.model_dump_json(indent=2)}")
