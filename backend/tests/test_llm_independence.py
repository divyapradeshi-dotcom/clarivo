from __future__ import annotations

import ast
import uuid
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from google.genai import errors as genai_errors
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import ClerkUser
from app.clarification.clarification_service import (
    ClarificationService,
    InMemoryClarificationSessionStore,
)
from app.clarification.semantic_layer import SemanticLayer
from app.config import Settings
from app.conversation.conversation_service import ConversationService
from app.conversation.followup_analyzer import FollowUpAnalyzer
from app.database.models import AppBase
from app.intent.analyzer import IntentAnalyzer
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
)
from app.routes.clarification import analyze_clarification
from app.routes.conversation import resolve_clarifications, send_message
from app.routes.intent import analyze_intent
from app.schemas.clarification_models import (
    ClarificationAnalyzeRequest,
    ClarificationAnswer,
    LLMSemanticAssessment,
)
from app.schemas.conversation_models import (
    ConversationClarificationResolveRequest,
    ConversationMessageRequest,
    ConversationState,
)
from app.schemas.intent_models import IntentAnalysis, IntentAnalyzeRequest
from app.schemas.schema_models import ColumnInfo, DatabaseSchema, TableInfo
from app.services.schema_cache import SchemaCache
from app.services.schema_formatter import format_schema_for_llm

_TEST_USER = ClerkUser(
    user_id=uuid.UUID("00000000-0000-4000-8000-000000000012"),
    clerk_user_id="user_llm_independence_test",
    role="Member",
)


class _MockLLMProvider(LLMProvider):
    """Mocked LLMProvider that never calls Gemini and can simulate responses or errors."""

    def __init__(self, *, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[str] = []

    def generate_structured_output(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type,
        config: LLMGenerationConfig | None = None,
    ):
        self.calls.append(response_model.__name__)
        if self.error is not None:
            raise self.error

        if response_model is IntentAnalysis:
            return IntentAnalysis(
                intent="sql_query",
                confidence=0.95,
                explanation="Mocked analytical SQL intent.",
                requires_database=True,
            )
        if response_model is LLMSemanticAssessment:
            return LLMSemanticAssessment(
                is_supported=True,
                explanation="Question clearly maps to orders table.",
                missing_elements=[],
                detected_mappings=[],
                assumptions=["Using orders table."],
                candidate_questions=[],
            )
        raise AssertionError(f"Unexpected response_model: {response_model}")


def _sample_schema() -> DatabaseSchema:
    return DatabaseSchema(
        database="clarivo",
        schema_name="public",
        extracted_at=datetime.now(timezone.utc),
        tables=[
            TableInfo(
                schema_name="public",
                table_name="orders",
                description="Customer orders",
                columns=[
                    ColumnInfo(
                        name="order_id",
                        data_type="character varying",
                        is_nullable=False,
                        is_primary_key=True,
                    ),
                    ColumnInfo(
                        name="order_purchase_timestamp",
                        data_type="timestamp without time zone",
                        is_nullable=False,
                    ),
                ],
                primary_key=["order_id"],
            )
        ],
        relationships=[],
    )


@pytest.fixture
def sqlite_db() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {"app": None}},
    )

    @event.listens_for(engine, "connect")
    def _enable_fks(dbapi_conn, _conn_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    AppBase.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        AppBase.metadata.drop_all(bind=engine)
        engine.dispose()


def test_only_llm_provider_layer_imports_gemini_sdk() -> None:
    """Verify google.genai and GeminiProvider are isolated inside app/llm/."""
    app_dir = Path(__file__).resolve().parents[1] / "app"
    for py_file in app_dir.rglob("*.py"):
        rel = py_file.relative_to(app_dir).as_posix()
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=rel)
        imported_modules: list[str] = []
        imported_names: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported_modules.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imported_modules.append(node.module)
                imported_names.extend(alias.name for alias in node.names)

        if rel != "llm/gemini_provider.py":
            assert not any(m.startswith("google.genai") or m == "google" for m in imported_modules), (
                f"Direct google.genai import found outside gemini_provider.py in {rel}"
            )
        if not rel.startswith("llm/"):
            assert "GeminiProvider" not in imported_names, (
                f"GeminiProvider imported directly by business logic in {rel}"
            )


def test_schema_cache_and_formatter_independent_of_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    """Schema extraction, caching, and formatting work with GEMINI_API_KEY unset."""
    monkeypatch.setenv("GEMINI_API_KEY", "")
    settings = Settings(
        APP_READONLY_PASSWORD="ro",
        APP_USER_PASSWORD="rw",
        GEMINI_API_KEY=None,
    )
    assert settings.GEMINI_API_KEY is None

    fake_schema = _sample_schema()
    monkeypatch.setattr(
        "app.services.schema_cache.extract_database_schema",
        lambda **kwargs: fake_schema,
    )

    cache = SchemaCache(engine=MagicMock(), database_name="clarivo")
    entry = cache.get_formatted_schema("public")
    assert entry.schema.database == "clarivo"
    assert "TABLE: orders" in entry.formatted
    assert format_schema_for_llm(fake_schema) == entry.formatted


def test_business_logic_runs_with_mocked_llm_without_gemini_key() -> None:
    """Intent, Clarification, and Conversation services operate cleanly with a mocked LLMProvider."""
    mock_llm = _MockLLMProvider()
    intent_analyzer = IntentAnalyzer(provider=mock_llm, schema_provider=lambda _s: "TABLE: orders")
    intent_result = intent_analyzer.analyze("How many orders are there?")
    assert intent_result.intent == "sql_query"

    clarification_service = ClarificationService(
        provider=mock_llm,
        semantic_layer=SemanticLayer(schema_provider=lambda _s: _sample_schema()),
        intent_analyzer=intent_analyzer,
        session_store=InMemoryClarificationSessionStore(),
    )
    clar_result = clarification_service.analyze(question="Count all orders.")
    assert clar_result.status == "clear"
    assert clar_result.needs_clarification is False
    assert "IntentAnalysis" in mock_llm.calls
    assert "LLMSemanticAssessment" in mock_llm.calls


@pytest.mark.parametrize(
    "exc",
    [
        LLMRateLimitError("Quota exceeded"),
        LLMTimeoutError("Request timed out"),
        LLMNetworkError("Gemini service unavailable"),
        LLMConfigurationError("GEMINI_API_KEY is missing"),
    ],
)
def test_conversation_service_handles_llm_failures_gracefully_and_allows_retry(
    sqlite_db: Session,
    exc: Exception,
) -> None:
    """When Gemini fails/times out/hits quota, ConversationService sets ERROR state, releases lock, and allows retry."""
    failing_llm = _MockLLMProvider(error=exc)
    schema = _sample_schema()
    semantic_layer = SemanticLayer(schema_provider=lambda _s: schema)

    failing_service = ConversationService(
        followup_analyzer=FollowUpAnalyzer(
            provider=failing_llm,
            intent_analyzer=IntentAnalyzer(provider=failing_llm, schema_provider=lambda _s: "TABLE: orders"),
        ),
        clarification_service=ClarificationService(
            provider=failing_llm,
            semantic_layer=semantic_layer,
            intent_analyzer=IntentAnalyzer(provider=failing_llm, schema_provider=lambda _s: "TABLE: orders"),
            session_store=InMemoryClarificationSessionStore(),
        ),
    )

    conv = failing_service.create_conversation(sqlite_db, title="Graceful Error Test")
    with pytest.raises(type(exc)):
        failing_service.send_message(sqlite_db, conv.conversation_id, message="Count orders")

    state_after_err = failing_service.get_conversation_state(sqlite_db, conv.conversation_id)
    assert state_after_err.state == ConversationState.ERROR
    assert state_after_err.active_request_id is None

    # Subsequent retry with a healthy provider should succeed (ERROR -> ANALYZING -> READY)
    healthy_llm = _MockLLMProvider()
    healthy_service = ConversationService(
        followup_analyzer=FollowUpAnalyzer(
            provider=healthy_llm,
            intent_analyzer=IntentAnalyzer(provider=healthy_llm, schema_provider=lambda _s: "TABLE: orders"),
        ),
        clarification_service=ClarificationService(
            provider=healthy_llm,
            semantic_layer=semantic_layer,
            intent_analyzer=IntentAnalyzer(provider=healthy_llm, schema_provider=lambda _s: "TABLE: orders"),
            session_store=InMemoryClarificationSessionStore(),
        ),
    )
    retry_resp = healthy_service.send_message(sqlite_db, conv.conversation_id, message="Count orders")
    assert retry_resp.state == ConversationState.READY


@pytest.mark.parametrize(
    ("exc", "expected_status"),
    [
        (LLMRateLimitError("Quota exceeded"), 429),
        (LLMTimeoutError("Timed out"), 504),
        (LLMConfigurationError("Missing key"), 503),
        (LLMAuthenticationError("Invalid key"), 503),
        (LLMNetworkError("Service unavailable"), 502),
        (LLMResponseValidationError("Invalid JSON"), 502),
    ],
)
def test_route_handlers_map_gemini_errors_gracefully(
    sqlite_db: Session,
    exc: Exception,
    expected_status: int,
) -> None:
    """All LLM-backed route handlers map provider errors to clean HTTP status codes."""
    failing_llm = _MockLLMProvider(error=exc)
    analyzer = IntentAnalyzer(provider=failing_llm, schema_provider=lambda _s: None)

    with pytest.raises(HTTPException) as intent_exc:
        analyze_intent(IntentAnalyzeRequest(question="Count orders"), analyzer=analyzer)
    assert intent_exc.value.status_code == expected_status

    clar_service = ClarificationService(
        provider=failing_llm,
        semantic_layer=SemanticLayer(schema_provider=lambda _s: _sample_schema()),
        intent_analyzer=analyzer,
        session_store=InMemoryClarificationSessionStore(),
    )
    with pytest.raises(HTTPException) as clar_exc:
        analyze_clarification(
            ClarificationAnalyzeRequest(question="Count orders"),
            service=clar_service,
        )
    assert clar_exc.value.status_code == expected_status

    conv_service = ConversationService(
        followup_analyzer=FollowUpAnalyzer(provider=failing_llm, intent_analyzer=analyzer),
        clarification_service=clar_service,
    )
    conv = conv_service.create_conversation(sqlite_db, title="Route Error Test")
    with pytest.raises(HTTPException) as conv_exc:
        send_message(
            conv.conversation_id,
            ConversationMessageRequest(message="Count orders"),
            db=sqlite_db,
            user=_TEST_USER,
            service=conv_service,
        )
    assert conv_exc.value.status_code == expected_status

    with pytest.raises(HTTPException) as resolve_exc:
        resolve_clarifications(
            conv.conversation_id,
            ConversationClarificationResolveRequest(
                answers=[ClarificationAnswer(question_id="metric", selected_option="Count")]
            ),
            db=sqlite_db,
            user=_TEST_USER,
            service=conv_service,
        )
    assert resolve_exc.value.status_code == expected_status


def test_gemini_provider_handles_503_unavailable_with_retries() -> None:
    """GeminiProvider retries HTTP 503 UNAVAILABLE errors and raises LLMNetworkError when exhausted."""
    sleep_calls: list[float] = []
    err_503 = genai_errors.APIError(
        503,
        {"error": {"code": 503, "status": "UNAVAILABLE", "message": "Service unavailable"}},
        None,
    )
    fake_models = SimpleNamespace(generate_content=MagicMock(side_effect=[err_503, err_503, err_503]))
    fake_client = SimpleNamespace(models=fake_models)

    provider = GeminiProvider(
        api_key="fake-key",
        model="gemini-2.5-flash",
        max_retries=2,
        base_backoff_seconds=0.1,
        client_factory=lambda _k, _t: fake_client,
        sleep_fn=sleep_calls.append,
    )

    with pytest.raises(LLMNetworkError, match="503"):
        provider.generate_structured_output(
            system_prompt="sys",
            user_prompt="usr",
            response_model=IntentAnalysis,
        )

    assert fake_models.generate_content.call_count == 3
    assert sleep_calls == [0.1, 0.2]
