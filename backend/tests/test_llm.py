import json
from types import SimpleNamespace
from typing import Any

import pytest
from google.genai import errors as genai_errors
from pydantic import ValidationError

from app.config import Settings
from app.llm import (
    GeminiProvider,
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMGenerationConfig,
    LLMNetworkError,
    LLMProvider,
    LLMRateLimitError,
    LLMResponseValidationError,
    LLMTimeoutError,
    get_llm_provider,
)
from app.schemas.llm_models import TextToSQLResponse


class _FakeModels:
    def __init__(self, outcomes: list[Any]) -> None:
        self._outcomes = list(outcomes)
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, *, model: str, contents: str, config: Any) -> Any:
        self.calls.append({"model": model, "contents": contents, "config": config})
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class _FakeClient:
    def __init__(self, outcomes: list[Any]) -> None:
        self.models = _FakeModels(outcomes)


def _make_provider(
    outcomes: list[Any],
    *,
    max_retries: int = 2,
    timeout_seconds: float = 15.0,
    base_backoff_seconds: float = 0.5,
) -> tuple[GeminiProvider, list[tuple[str, int]], list[float], _FakeClient]:
    created_clients: list[tuple[str, int]] = []
    sleep_calls: list[float] = []
    fake_client = _FakeClient(outcomes)

    def client_factory(api_key: str, timeout_ms: int) -> _FakeClient:
        created_clients.append((api_key, timeout_ms))
        return fake_client

    provider = GeminiProvider(
        api_key="test-fake-key",
        model="gemini-2.5-flash",
        timeout_seconds=timeout_seconds,
        max_retries=max_retries,
        base_backoff_seconds=base_backoff_seconds,
        client_factory=client_factory,
        sleep_fn=sleep_calls.append,
    )
    return provider, created_clients, sleep_calls, fake_client


def _make_api_error(
    code: int,
    status: str,
    message: str = "API error",
    *,
    details: list[dict[str, Any]] | None = None,
    headers: dict[str, str] | None = None,
) -> genai_errors.APIError:
    error_body: dict[str, Any] = {"code": code, "status": status, "message": message}
    if details is not None:
        error_body["details"] = details
    response = SimpleNamespace(headers=headers or {}) if headers is not None else None
    return genai_errors.APIError(
        code,
        {"error": error_body},
        response,
    )


def test_text_to_sql_response_validation_rules() -> None:
    valid = TextToSQLResponse(
        intent="count_orders",
        sql="SELECT COUNT(*) FROM orders;",
        explanation="Counts all rows in the orders table.",
        confidence=0.92,
    )
    assert valid.intent == "count_orders"
    assert valid.confidence == 0.92

    # Invalid confidence (> 1.0, < 0.0, NaN)
    with pytest.raises(ValidationError):
        TextToSQLResponse(intent="x", sql=None, explanation="y", confidence=1.5)
    with pytest.raises(ValidationError):
        TextToSQLResponse(intent="x", sql=None, explanation="y", confidence=-0.1)
    with pytest.raises(ValidationError):
        TextToSQLResponse(intent="x", sql=None, explanation="y", confidence=float("nan"))

    # Missing required field
    with pytest.raises(ValidationError):
        TextToSQLResponse.model_validate({"intent": "x", "confidence": 0.5})

    # Extra unexpected field rejected
    with pytest.raises(ValidationError):
        TextToSQLResponse.model_validate(
            {
                "intent": "x",
                "sql": None,
                "explanation": "y",
                "confidence": 0.5,
                "unexpected": True,
            }
        )


def test_gemini_successful_structured_response() -> None:
    payload = {
        "intent": "top_customers",
        "sql": "SELECT customer_id, SUM(total_amount) FROM orders GROUP BY customer_id LIMIT 5;",
        "explanation": "Aggregates total order amount per customer.",
        "confidence": 0.95,
    }
    provider, created_clients, sleep_calls, fake_client = _make_provider(
        [SimpleNamespace(text=json.dumps(payload))],
        timeout_seconds=20.0,
    )

    result = provider.generate_structured_output(
        system_prompt="You are a PostgreSQL assistant.",
        user_prompt="Show top 5 customers by spend.",
        response_model=TextToSQLResponse,
    )

    assert isinstance(result, TextToSQLResponse)
    assert result.intent == "top_customers"
    assert result.sql == payload["sql"]
    assert result.confidence == 0.95
    assert created_clients == [("test-fake-key", 20000)]
    assert sleep_calls == []
    assert len(fake_client.models.calls) == 1
    call_cfg = fake_client.models.calls[0]["config"]
    assert call_cfg.response_mime_type == "application/json"
    assert call_cfg.response_json_schema == TextToSQLResponse.model_json_schema()


def test_gemini_pydantic_validation_failure_not_retried() -> None:
    bad_payload = json.dumps(
        {
            "intent": "bad",
            "sql": "SELECT 1;",
            "explanation": "Invalid confidence",
            "confidence": 2.5,
        }
    )
    provider, _, sleep_calls, fake_client = _make_provider(
        [SimpleNamespace(text=bad_payload)],
        max_retries=3,
    )

    with pytest.raises(LLMResponseValidationError):
        provider.generate_structured_output(
            system_prompt="sys",
            user_prompt="usr",
            response_model=TextToSQLResponse,
        )

    assert len(fake_client.models.calls) == 1
    assert sleep_calls == []


def test_gemini_malformed_json_raises_validation_error() -> None:
    provider, _, sleep_calls, _ = _make_provider(
        [SimpleNamespace(text="{not valid json")],
        max_retries=2,
    )

    with pytest.raises(LLMResponseValidationError):
        provider.generate_structured_output(
            system_prompt="sys",
            user_prompt="usr",
            response_model=TextToSQLResponse,
        )
    assert sleep_calls == []


def test_gemini_timeout_retries_and_exhausts() -> None:
    provider, created_clients, sleep_calls, fake_client = _make_provider(
        [TimeoutError("timed out"), TimeoutError("timed out"), TimeoutError("timed out")],
        max_retries=2,
        base_backoff_seconds=0.5,
    )

    with pytest.raises(LLMTimeoutError):
        provider.generate_structured_output(
            system_prompt="sys",
            user_prompt="usr",
            response_model=TextToSQLResponse,
            config=LLMGenerationConfig(timeout_seconds=5.0),
        )

    assert len(fake_client.models.calls) == 3
    assert sleep_calls == [0.5, 1.0]
    assert ("test-fake-key", 5000) in created_clients


def test_gemini_network_failure_retries_then_succeeds() -> None:
    valid_payload = json.dumps(
        {
            "intent": "count_users",
            "sql": "SELECT COUNT(*) FROM users;",
            "explanation": "Counts users.",
            "confidence": 0.88,
        }
    )
    provider, _, sleep_calls, fake_client = _make_provider(
        [
            ConnectionError("connection reset"),
            _make_api_error(503, "UNAVAILABLE", "Service unavailable"),
            SimpleNamespace(text=valid_payload),
        ],
        max_retries=3,
        base_backoff_seconds=1.0,
    )

    result = provider.generate_structured_output(
        system_prompt="sys",
        user_prompt="usr",
        response_model=TextToSQLResponse,
    )

    assert result.intent == "count_users"
    assert len(fake_client.models.calls) == 3
    assert sleep_calls == [1.0, 2.0]


def test_gemini_rate_limit_retries_and_respects_max_retries() -> None:
    rate_limit_err = _make_api_error(429, "RESOURCE_EXHAUSTED", "Quota exceeded")
    provider, _, sleep_calls, fake_client = _make_provider(
        [rate_limit_err, rate_limit_err],
        max_retries=1,
        base_backoff_seconds=0.25,
    )

    with pytest.raises(LLMRateLimitError):
        provider.generate_structured_output(
            system_prompt="sys",
            user_prompt="usr",
            response_model=TextToSQLResponse,
        )

    assert len(fake_client.models.calls) == 2
    assert sleep_calls == [0.25]


def test_gemini_invalid_api_key_not_retried() -> None:
    auth_err = _make_api_error(401, "UNAUTHENTICATED", "API_KEY_INVALID")
    provider, _, sleep_calls, fake_client = _make_provider(
        [auth_err],
        max_retries=3,
    )

    with pytest.raises(LLMAuthenticationError):
        provider.generate_structured_output(
            system_prompt="sys",
            user_prompt="usr",
            response_model=TextToSQLResponse,
        )

    assert len(fake_client.models.calls) == 1
    assert sleep_calls == []


def test_provider_factory_behavior() -> None:
    settings = Settings(
        APP_READONLY_PASSWORD="ro",
        APP_USER_PASSWORD="rw",
        LLM_PROVIDER="gemini",
        GEMINI_API_KEY="fake-key-for-factory",
        GEMINI_MODEL="gemini-2.5-flash",
        LLM_TIMEOUT_SECONDS=25.0,
        LLM_MAX_RETRIES=2,
    )
    provider = get_llm_provider(settings)
    assert isinstance(provider, LLMProvider)
    assert isinstance(provider, GeminiProvider)

    bad_provider_settings = Settings(
        APP_READONLY_PASSWORD="ro",
        APP_USER_PASSWORD="rw",
        LLM_PROVIDER="unknown_llm",
        GEMINI_API_KEY="fake-key",
    )
    with pytest.raises(LLMConfigurationError, match="Unsupported LLM_PROVIDER"):
        get_llm_provider(bad_provider_settings)

    missing_key_settings = Settings(
        APP_READONLY_PASSWORD="ro",
        APP_USER_PASSWORD="rw",
        LLM_PROVIDER="gemini",
        GEMINI_API_KEY=None,
    )
    with pytest.raises(LLMConfigurationError, match="GEMINI_API_KEY"):
        get_llm_provider(missing_key_settings)


def test_gemini_daily_quota_exhaustion_not_retried() -> None:
    daily_err = _make_api_error(
        429,
        "RESOURCE_EXHAUSTED",
        "You exceeded your current quota, please check your plan and billing details. Please retry in 16h0m0s.",
        details=[
            {
                "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                "violations": [
                    {
                        "quotaMetric": "generativelanguage.googleapis.com/generate_content_free_tier_requests",
                        "quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier",
                    }
                ],
            },
            {
                "@type": "type.googleapis.com/google.rpc.RetryInfo",
                "retryDelay": "57600s",
            },
        ],
    )
    provider, _, sleep_calls, fake_client = _make_provider(
        [daily_err],
        max_retries=3,
        base_backoff_seconds=1.0,
    )

    with pytest.raises(LLMRateLimitError) as exc_info:
        provider.generate_structured_output(
            system_prompt="sys",
            user_prompt="usr",
            response_model=TextToSQLResponse,
        )

    assert len(fake_client.models.calls) == 1
    assert sleep_calls == []
    msg = str(exc_info.value)
    assert "daily quota exhausted" in msg.lower()
    assert "16.0h" in msg
    assert "test-fake-key" not in msg


def test_gemini_long_retry_delay_in_message_treated_as_daily_quota() -> None:
    long_delay_err = _make_api_error(
        429,
        "RESOURCE_EXHAUSTED",
        "Quota exceeded. Please retry in 16h2m5s. Key=test-fake-key",
    )
    provider, _, sleep_calls, fake_client = _make_provider(
        [long_delay_err],
        max_retries=3,
    )

    with pytest.raises(LLMRateLimitError) as exc_info:
        provider.generate_structured_output(
            system_prompt="sys",
            user_prompt="usr",
            response_model=TextToSQLResponse,
        )

    assert len(fake_client.models.calls) == 1
    assert sleep_calls == []
    assert "daily quota exhausted" in str(exc_info.value).lower()
    assert "test-fake-key" not in str(exc_info.value)


def test_gemini_temporary_rate_limit_respects_google_retry_info_and_succeeds() -> None:
    valid_payload = json.dumps(
        {
            "intent": "count_orders",
            "sql": "SELECT COUNT(*) FROM orders;",
            "explanation": "Counts orders.",
            "confidence": 0.9,
        }
    )
    temp_rate_err = _make_api_error(
        429,
        "RESOURCE_EXHAUSTED",
        "Rate limit exceeded for requests per minute.",
        details=[
            {
                "@type": "type.googleapis.com/google.rpc.RetryInfo",
                "retryDelay": "3s",
            }
        ],
    )
    provider, _, sleep_calls, fake_client = _make_provider(
        [temp_rate_err, SimpleNamespace(text=valid_payload)],
        max_retries=2,
        base_backoff_seconds=0.5,
    )

    result = provider.generate_structured_output(
        system_prompt="sys",
        user_prompt="usr",
        response_model=TextToSQLResponse,
    )

    assert result.intent == "count_orders"
    assert len(fake_client.models.calls) == 2
    assert sleep_calls == [3.0]


def test_gemini_temporary_rate_limit_respects_retry_after_header_and_max_retries() -> None:
    temp_rate_err = _make_api_error(
        429,
        "RESOURCE_EXHAUSTED",
        "Too many requests.",
        headers={"Retry-After": "4"},
    )
    provider, _, sleep_calls, fake_client = _make_provider(
        [temp_rate_err, temp_rate_err],
        max_retries=1,
        base_backoff_seconds=0.5,
    )

    with pytest.raises(LLMRateLimitError) as exc_info:
        provider.generate_structured_output(
            system_prompt="sys",
            user_prompt="usr",
            response_model=TextToSQLResponse,
        )

    assert len(fake_client.models.calls) == 2
    assert sleep_calls == [4.0]
    assert "temporary rate limit" in str(exc_info.value).lower()


def test_gemini_configuration_error_not_retried() -> None:
    bad_req_err = _make_api_error(400, "INVALID_ARGUMENT", "Bad model request")
    provider, _, sleep_calls, fake_client = _make_provider(
        [bad_req_err],
        max_retries=3,
    )

    with pytest.raises(LLMConfigurationError):
        provider.generate_structured_output(
            system_prompt="sys",
            user_prompt="usr",
            response_model=TextToSQLResponse,
        )

    assert len(fake_client.models.calls) == 1
    assert sleep_calls == []
