from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, TypeVar

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool

from app.ask.history import AskHistoryStore, ask_conversation_uuid
from app.ask.rate_limit import InMemoryRateLimiter, RateLimitExceededError
from app.ask.schema_context import build_ask_schema
from app.ask.service import (
    DEFAULT_CLARIFICATION_MESSAGE,
    AskGenerationError,
    AskPermissionError,
    AskService,
)
from app.auth import ClerkUser, get_current_user
from app.clarification.clarification_service import ClarificationService
from app.clarification.semantic_layer import SemanticLayer
from app.database.models import AppBase, Conversation, Message
from app.llm.base import LLMGenerationConfig, LLMProvider
from app.llm.exceptions import LLMTimeoutError
from app.main import app
from app.routes.ask import get_ask_service, require_ask_user
from app.schemas.ask_models import (
    AskAnswerOutput,
    AskClarificationQuestion,
    AskHistoryTurn,
    AskResponse,
    AskSQLOutput,
)
from app.schemas.clarification_models import (
    ClarificationAnalyzeResponse,
    ClarificationQuestion,
    LLMRewriteOutput,
    LLMSemanticAssessment,
)
from app.schemas.intent_models import IntentAnalysis
from app.schemas.schema_models import ColumnInfo, DatabaseSchema, TableInfo
from app.services.schema_formatter import format_schema_for_llm
from app.sql.executor import SecureSQLExecutor

T = TypeVar("T", bound=BaseModel)


class FakeLLMProvider(LLMProvider):
    """Deterministic fake LLM provider that records prompts and returns queued responses."""

    def __init__(self, responses: list[BaseModel | Exception]) -> None:
        self._responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def generate_structured_output(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        config: LLMGenerationConfig | None = None,
    ) -> T:
        self.calls.append(
            {
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
                "response_model": response_model,
                "config": config,
            }
        )
        if not self._responses:
            raise AssertionError("FakeLLMProvider has no queued response.")
        response = self._responses.pop(0)
        if isinstance(response, Exception):
            raise response
        assert isinstance(response, response_model), (
            f"Expected {response_model.__name__}, got {type(response).__name__}"
        )
        return response


def _schema(*, include_secret_table: bool = True) -> DatabaseSchema:
    tables = [
        TableInfo(
            schema_name="public",
            table_name="customers",
            columns=[
                ColumnInfo(name="customer_id", data_type="text", is_nullable=False, is_primary_key=True),
                ColumnInfo(name="customer_unique_id", data_type="text", is_nullable=True),
                ColumnInfo(name="customer_state", data_type="text", is_nullable=True),
                ColumnInfo(name="token", data_type="text", is_nullable=True),
            ],
            primary_key=["customer_id"],
        ),
        TableInfo(
            schema_name="public",
            table_name="orders",
            columns=[
                ColumnInfo(name="order_id", data_type="text", is_nullable=False, is_primary_key=True),
                ColumnInfo(name="customer_id", data_type="text", is_nullable=True, is_foreign_key=True),
                ColumnInfo(name="order_status", data_type="text", is_nullable=True),
                ColumnInfo(name="order_purchase_timestamp", data_type="timestamp", is_nullable=True),
            ],
            primary_key=["order_id"],
        ),
        TableInfo(
            schema_name="public",
            table_name="order_payments",
            columns=[
                ColumnInfo(name="order_id", data_type="text", is_nullable=False, is_primary_key=True),
                ColumnInfo(name="payment_value", data_type="numeric", is_nullable=True),
            ],
            primary_key=["order_id"],
        ),
    ]
    if include_secret_table:
        tables.append(
            TableInfo(
                schema_name="public",
                table_name="secret_table",
                columns=[
                    ColumnInfo(name="id", data_type="integer", is_nullable=False),
                    ColumnInfo(name="token", data_type="text", is_nullable=True),
                ],
            )
        )
    return DatabaseSchema(
        database="clarivo_test",
        schema_name="public",
        extracted_at=datetime.now(timezone.utc),
        tables=tables,
        relationships=[],
    )


def _sqlite_engine() -> Engine:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE customers (
                    customer_id TEXT PRIMARY KEY,
                    customer_unique_id TEXT,
                    customer_state TEXT,
                    token TEXT
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE orders (
                    order_id TEXT PRIMARY KEY,
                    customer_id TEXT,
                    order_status TEXT,
                    order_purchase_timestamp TEXT
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE order_payments (
                    order_id TEXT PRIMARY KEY,
                    payment_value REAL
                )
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO customers (customer_id, customer_unique_id, customer_state, token)
                VALUES
                    ('c1', 'u1', 'SP', 'secret-1'),
                    ('c2', 'u2', 'SP', 'secret-2'),
                    ('c3', 'u3', 'RJ', 'secret-3')
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO orders (order_id, customer_id, order_status, order_purchase_timestamp)
                VALUES
                    ('o1', 'c1', 'delivered', '2026-11-01 10:00:00'),
                    ('o2', 'c2', 'delivered', '2026-11-02 10:00:00'),
                    ('o3', 'c3', 'shipped', '2026-11-03 10:00:00')
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO order_payments (order_id, payment_value)
                VALUES ('o1', 100.5), ('o2', 250.0), ('o3', 75.25)
                """
            )
        )
    return engine


class _ClearClarificationService:
    """Stub that reports every question as clear so SQL-focused tests stay isolated."""

    def __init__(self) -> None:
        self.analyze_calls: list[dict[str, Any]] = []

    def analyze(
        self,
        *,
        question: str,
        schema_name: str = "public",
        session_id: str | None = None,
        business_definitions: Any = None,
        conversation_history: list[dict[str, str]] | None = None,
    ) -> ClarificationAnalyzeResponse:
        self.analyze_calls.append(
            {
                "question": question,
                "schema_name": schema_name,
                "conversation_history": conversation_history,
            }
        )
        return ClarificationAnalyzeResponse(
            status="clear",
            needs_clarification=False,
            session_id=session_id or "test-session",
            rewritten_question=question,
        )

    def resolve(self, **kwargs: Any) -> Any:  # pragma: no cover - never used in clear stub
        raise AssertionError("ClearClarificationService should not be asked to resolve answers.")


def _build_service(
    provider: FakeLLMProvider,
    *,
    max_sql_attempts: int = 2,
    rate_limiter: InMemoryRateLimiter | None = None,
    clarification_service: Any = None,
) -> AskService:
    return AskService(
        provider=provider,
        schema_provider=_schema,
        executor=SecureSQLExecutor(engine=_sqlite_engine()),
        rate_limiter=rate_limiter,
        max_sql_attempts=max_sql_attempts,
        clarification_service=clarification_service or _ClearClarificationService(),
    )


def test_build_ask_schema_filters_tables_and_hidden_columns() -> None:
    filtered = build_ask_schema(
        _schema(),
        allowed_tables=["customers", "orders"],
        hidden_columns=["token", "customer_unique_id"],
    )
    table_names = [table.table_name for table in filtered.tables]
    assert table_names == ["customers", "orders"]

    customers = filtered.tables[0]
    assert customers.description is not None
    assert [col.name for col in customers.columns] == [
        "customer_id",
        "customer_state",
    ]
    assert all(col.description for col in customers.columns)

    formatted = format_schema_for_llm(filtered)
    assert "secret_table" not in formatted
    assert "token" not in formatted
    assert "customer_unique_id" not in formatted
    assert "TABLE: customers" in formatted
    assert "DESCRIPTION:" in formatted


def test_ask_service_returns_grounded_result_with_bar_chart() -> None:
    provider = FakeLLMProvider(
        [
            AskSQLOutput(
                sql=(
                    "SELECT customer_state AS state, COUNT(*) AS customers "
                    "FROM customers GROUP BY customer_state ORDER BY customers DESC"
                )
            ),
            AskAnswerOutput(answer="SP has the most customers with 2, while RJ has 1."),
        ]
    )
    service = _build_service(provider)

    response = service.answer(
        question="Customers by state",
        conversation_id="chat-1",
        user_id=uuid.uuid4(),
        role="Analyst",
    )

    assert response.answer == "SP has the most customers with 2, while RJ has 1."
    assert response.columns == ["state", "customers"]
    assert response.rows == [["SP", 2], ["RJ", 1]]
    assert response.row_count == 2
    assert response.verified is True
    assert response.error is None
    assert response.chart is not None
    assert response.chart.type == "bar"
    assert response.chart.x == "state"
    assert response.chart.y == "customers"
    assert response.duration_ms >= 0

    assert len(provider.calls) == 2
    sql_prompt = provider.calls[0]["user_prompt"]
    assert "Customer records and locations" in sql_prompt
    assert "secret_table" not in sql_prompt
    assert "token" not in sql_prompt
    assert "CURRENT DATE:" in sql_prompt
    answer_prompt = provider.calls[1]["user_prompt"]
    assert "Customers by state" in answer_prompt
    assert '"state": "SP"' in answer_prompt
    assert '"customers": 2' in answer_prompt
    assert "Do not add any number" in answer_prompt


def test_ask_service_empty_result_uses_exact_message_without_answer_llm() -> None:
    provider = FakeLLMProvider(
        [
            AskSQLOutput(
                sql="SELECT customer_state AS state FROM customers WHERE customer_state = 'XX'"
            )
        ]
    )
    service = _build_service(provider)

    response = service.answer(
        question="Customers in XX",
        conversation_id="chat-empty",
        user_id=uuid.uuid4(),
        role="Admin",
    )

    assert response.answer == "No data found for that question."
    assert response.rows == []
    assert response.row_count == 0
    assert response.verified is True
    assert response.chart is None
    assert len(provider.calls) == 1


def test_ask_service_all_null_aggregate_uses_no_data_message() -> None:
    provider = FakeLLMProvider(
        [
            AskSQLOutput(
                sql=(
                    "SELECT SUM(payment_value) AS revenue FROM order_payments "
                    "WHERE order_id = 'missing-order'"
                )
            )
        ]
    )
    service = _build_service(provider)

    response = service.answer(
        question="Revenue last 30 days",
        conversation_id="chat-null",
        user_id=uuid.uuid4(),
        role="Analyst",
    )

    assert response.answer == "No data found for that question."
    assert response.rows == [[None]]
    assert response.row_count == 1
    assert response.verified is True
    assert response.chart is None
    assert len(provider.calls) == 1


def test_ask_service_returns_clarification_instead_of_guessing() -> None:
    provider = FakeLLMProvider(
        [AskSQLOutput(sql="", clarification="Do you want revenue or order count?")]
    )
    service = _build_service(provider)

    response = service.answer(
        question="How are we doing this month?",
        conversation_id="chat-clarify",
        user_id=uuid.uuid4(),
        role="Viewer",
    )

    assert response.type == "clarification"
    assert response.answer == "Do you want revenue or order count?"
    assert response.message == "Do you want revenue or order count?"
    assert response.questions == []
    assert response.sql == ""
    assert response.columns == []
    assert response.rows == []
    assert response.row_count == 0
    assert response.verified is False
    assert response.chart is None
    assert response.error is None
    assert len(provider.calls) == 1


class _ForbiddenClarificationService:
    """Stub that fails if the clarification engine is called (used for defaults/skip)."""

    def analyze(self, **kwargs: Any) -> Any:  # pragma: no cover - must not be called
        raise AssertionError("Clarification engine should not be called when skipping with defaults.")

    def resolve(self, **kwargs: Any) -> Any:  # pragma: no cover - must not be called
        raise AssertionError("Clarification engine should not be called when skipping with defaults.")


def _clarification_llm_provider(
    *,
    candidate_questions: list[ClarificationQuestion],
    missing_elements: list[str] | None = None,
) -> FakeLLMProvider:
    return FakeLLMProvider(
        [
            IntentAnalysis(
                intent="sql_query",
                confidence=0.95,
                explanation="Analytical data question.",
                requires_database=True,
            ),
            LLMSemanticAssessment(
                is_supported=True,
                ambiguous_terms=["sales"],
                missing_elements=missing_elements or [],
                candidate_questions=candidate_questions,
                explanation="Important details are missing.",
            ),
        ]
    )


def test_ask_service_reuses_phase6_clarification_engine_for_ambiguous_question() -> None:
    provider = _clarification_llm_provider(
        candidate_questions=[
            ClarificationQuestion(
                id="metric",
                question="What would you like to measure?",
                options=[
                    "Total payment value (order_payments.payment_value)",
                    "Number of orders",
                    "Fake metric (fake_table.fake_col)",
                ],
                category="missing_metric",
            ),
            ClarificationQuestion(
                id="grouping",
                question="How would you like to group the results?",
                options=["Overall total", "Monthly"],
                category="missing_grouping",
            ),
        ],
        missing_elements=["missing_metric", "missing_grouping"],
    )
    service = AskService(
        provider=provider,
        schema_provider=_schema,
        executor=SecureSQLExecutor(engine=_sqlite_engine()),
    )

    response = service.answer(
        question="Show me sales performance",
        conversation_id="chat-ambiguous",
        user_id=uuid.uuid4(),
        role="Analyst",
    )

    assert response.type == "clarification"
    assert response.message == DEFAULT_CLARIFICATION_MESSAGE
    assert response.sql == ""
    assert response.rows == []
    assert response.verified is False
    assert [question.id for question in response.questions] == ["metric", "grouping"]
    assert response.questions[0].label == "What would you like to measure?"
    assert response.questions[0].options == [
        "Total payment value (order_payments.payment_value)",
        "Number of orders",
    ]
    assert response.questions[0].multiple is False

    # Phase 6's own intent + semantic assessment models were used (no duplicate classifier).
    assert provider.calls[0]["response_model"] is IntentAnalysis
    assert provider.calls[1]["response_model"] is LLMSemanticAssessment
    assessment_prompt = provider.calls[1]["user_prompt"]
    assert "secret_table" not in assessment_prompt
    assert "token" not in assessment_prompt


def test_ask_service_resolves_clarification_answers_via_phase6_rewriter() -> None:
    provider = FakeLLMProvider(
        [
            LLMRewriteOutput(
                rewritten_question="Show total revenue last 30 days grouped by product category.",
                resolved_metrics=["revenue"],
                grouping=["product"],
                time_range="Last 30 days",
                remaining_ambiguities=[],
            ),
            AskSQLOutput(sql="SELECT COUNT(*) AS total_orders FROM orders"),
        ]
    )
    service = AskService(
        provider=provider,
        schema_provider=_schema,
        executor=SecureSQLExecutor(engine=_sqlite_engine()),
        max_sql_attempts=1,
    )

    response = service.answer(
        question="Show me sales performance",
        conversation_id="chat-resolve",
        user_id=uuid.uuid4(),
        role="Analyst",
        clarification_answers={
            "metric": "Total payment value (order_payments.payment_value)",
            "grouping": "Monthly",
        },
    )

    assert response.type == "answer"
    assert response.rows == [[3]]
    assert response.verified is True
    assert provider.calls[0]["response_model"] is LLMRewriteOutput
    rewrite_prompt = provider.calls[0]["user_prompt"]
    assert "Show me sales performance" in rewrite_prompt
    assert "Total payment value (order_payments.payment_value)" in rewrite_prompt
    assert provider.calls[1]["response_model"] is AskSQLOutput
    assert (
        "Show total revenue last 30 days grouped by product category."
        in provider.calls[1]["user_prompt"]
    )


@pytest.mark.parametrize(
    "clarification_answers",
    [
        {"__defaults": "true"},
        {"__free_text": "any"},
        {"__free_text": "just show me"},
        {"__free_text": "default"},
    ],
)
def test_ask_service_skip_defaults_states_assumptions(
    clarification_answers: dict[str, str],
) -> None:
    provider = FakeLLMProvider(
        [AskSQLOutput(sql="SELECT COUNT(*) AS total_orders FROM orders")]
    )
    service = AskService(
        provider=provider,
        schema_provider=_schema,
        executor=SecureSQLExecutor(engine=_sqlite_engine()),
        max_sql_attempts=1,
        clarification_service=_ForbiddenClarificationService(),
    )

    response = service.answer(
        question="Show me sales performance",
        conversation_id="chat-defaults",
        user_id=uuid.uuid4(),
        role="Analyst",
        clarification_answers=clarification_answers,
    )

    assert response.type == "answer"
    assert response.answer.startswith("Showing last 30 days, overall revenue.")
    prompt = provider.calls[0]["user_prompt"]
    assert "last 30 days" in prompt
    assert "overall revenue" in prompt


def test_ask_service_free_text_answer_is_rewritten_and_answered() -> None:
    provider = FakeLLMProvider(
        [
            LLMRewriteOutput(
                rewritten_question="Show total revenue last 30 days grouped by product.",
                remaining_ambiguities=[],
            ),
            AskSQLOutput(sql="SELECT COUNT(*) AS total_orders FROM orders"),
        ]
    )
    service = AskService(
        provider=provider,
        schema_provider=_schema,
        executor=SecureSQLExecutor(engine=_sqlite_engine()),
        max_sql_attempts=1,
    )

    response = service.answer(
        question="Show me sales performance",
        conversation_id="chat-free-text",
        user_id=uuid.uuid4(),
        role="Analyst",
        clarification_answers={"__free_text": "last 30 days revenue by product"},
    )

    assert response.type == "answer"
    assert response.rows == [[3]]
    assert provider.calls[0]["response_model"] is LLMRewriteOutput
    assert "last 30 days revenue by product" in provider.calls[0]["user_prompt"]


def test_ask_service_passes_history_to_phase6_engine() -> None:
    provider = FakeLLMProvider(
        [
            IntentAnalysis(
                intent="sql_query",
                confidence=0.95,
                explanation="Analytical data question.",
                requires_database=True,
            ),
            LLMSemanticAssessment(
                is_supported=True,
                explanation="The question is clear and maps directly to the schema.",
            ),
            AskSQLOutput(sql="SELECT COUNT(*) AS total_orders FROM orders"),
        ]
    )
    service = AskService(
        provider=provider,
        schema_provider=_schema,
        executor=SecureSQLExecutor(engine=_sqlite_engine()),
        max_sql_attempts=1,
    )

    response = service.answer(
        question="Count total orders by order_status in orders.",
        conversation_id="chat-history",
        user_id=uuid.uuid4(),
        role="Analyst",
        history=[
            AskHistoryTurn(role="user", content="Total revenue last 30 days by product"),
            AskHistoryTurn(role="assistant", content="Revenue was $1,000."),
        ],
    )

    assert response.type == "answer"
    assert provider.calls[1]["response_model"] is LLMSemanticAssessment
    assessment_prompt = provider.calls[1]["user_prompt"]
    assert "<conversation_history>" in assessment_prompt
    assert "Total revenue last 30 days by product" in assessment_prompt
    assert "Revenue was $1,000." in assessment_prompt


def test_ask_service_unsupported_question_raises_generation_error() -> None:
    provider = FakeLLMProvider(
        [
            IntentAnalysis(
                intent="sql_query",
                confidence=0.95,
                explanation="Analytical data question.",
                requires_database=True,
            ),
            LLMSemanticAssessment(
                is_supported=False,
                unsupported_reason="No employee or payroll tables exist in the schema.",
                explanation="Requested entities are not in the schema.",
            ),
        ]
    )
    service = AskService(
        provider=provider,
        schema_provider=_schema,
        executor=SecureSQLExecutor(engine=_sqlite_engine()),
        max_sql_attempts=1,
    )

    with pytest.raises(AskGenerationError):
        service.answer(
            question="Show employee salaries",
            conversation_id="chat-unsupported",
            user_id=uuid.uuid4(),
            role="Analyst",
        )


def test_ask_service_rejects_ungrounded_answer_and_falls_back() -> None:
    provider = FakeLLMProvider(
        [
            AskSQLOutput(
                sql=(
                    "SELECT customer_state AS state, COUNT(*) AS customers "
                    "FROM customers GROUP BY customer_state ORDER BY customers DESC"
                )
            ),
            AskAnswerOutput(answer="Revenue was $9,999 from 7 customers across 4 states."),
        ]
    )
    service = _build_service(provider)

    response = service.answer(
        question="Customers by state",
        conversation_id="chat-grounding",
        user_id=uuid.uuid4(),
        role="Analyst",
    )

    assert "9,999" not in response.answer
    assert "7" not in response.answer.replace("Returned 2 rows", "")
    assert "SP" in response.answer
    assert "2" in response.answer
    assert response.row_count == 2
    assert len(provider.calls) == 2


def test_ask_service_retries_invalid_sql_with_feedback() -> None:
    provider = FakeLLMProvider(
        [
            AskSQLOutput(sql="DELETE FROM customers"),
            AskSQLOutput(
                sql=(
                    "SELECT customer_state AS state FROM customers "
                    "WHERE customer_id = 'c1'"
                )
            ),
        ]
    )
    service = _build_service(provider)

    response = service.answer(
        question="State of customer c1",
        conversation_id="chat-retry",
        user_id=uuid.uuid4(),
        role="Admin",
    )

    assert response.rows == [["SP"]]
    assert response.row_count == 1
    assert response.verified is True
    assert len(provider.calls) == 2
    assert "PREVIOUS ATTEMPT VALIDATION FEEDBACK" in provider.calls[1]["user_prompt"]


def test_ask_service_formats_single_count_answer_without_currency_symbol() -> None:
    provider = FakeLLMProvider(
        [AskSQLOutput(sql="SELECT COUNT(*) AS total_orders FROM orders")]
    )
    service = _build_service(provider)

    response = service.answer(
        question="How many orders are there?",
        conversation_id="chat-count",
        user_id=uuid.uuid4(),
        role="Analyst",
    )

    assert response.rows == [[3]]
    assert response.answer == "Total orders: 3."
    assert "$" not in response.answer
    assert response.verified is True
    assert len(provider.calls) == 1


def test_ask_service_formats_multi_column_single_row_answer() -> None:
    provider = FakeLLMProvider(
        [
            AskSQLOutput(
                sql=(
                    "SELECT COUNT(*) AS total_orders, "
                    "SUM(payment_value) AS total_revenue FROM order_payments"
                )
            )
        ]
    )
    service = _build_service(provider)

    response = service.answer(
        question="Show me sales performance",
        conversation_id="chat-summary",
        user_id=uuid.uuid4(),
        role="Analyst",
    )

    assert response.rows == [[3, 425.75]]
    assert response.answer == (
        "Total orders: 3; Total revenue: $425.75."
    )
    assert "Found 1 result" not in response.answer
    assert response.verified is True


def test_ask_service_currency_detection_uses_column_tokens() -> None:
    provider = FakeLLMProvider(
        [
            AskSQLOutput(
                sql=(
                    "SELECT SUM(payment_value) AS total_paid, "
                    "COUNT(*) AS payment_count FROM order_payments"
                )
            )
        ]
    )
    service = _build_service(provider)

    response = service.answer(
        question="Show me total paid and payment count",
        conversation_id="chat-token-hints",
        user_id=uuid.uuid4(),
        role="Analyst",
    )

    assert response.rows == [[425.75, 3]]
    assert response.answer == "Total paid: $425.75; Payment count: 3."
    assert response.verified is True


def test_ask_service_blocks_disallowed_tables_and_hidden_columns() -> None:
    provider = FakeLLMProvider([AskSQLOutput(sql="SELECT token FROM secret_table")])
    service = _build_service(provider, max_sql_attempts=1)

    with pytest.raises(AskGenerationError):
        service.answer(
            question="Show me all tokens",
            conversation_id="chat-blocked",
            user_id=uuid.uuid4(),
            role="Admin",
        )

    assert len(provider.calls) == 1
    assert "secret_table" not in provider.calls[0]["user_prompt"]

    provider_hidden = FakeLLMProvider([AskSQLOutput(sql="SELECT token FROM customers")])
    service_hidden = _build_service(provider_hidden, max_sql_attempts=1)
    with pytest.raises(AskGenerationError):
        service_hidden.answer(
            question="Show all customer tokens",
            conversation_id="chat-hidden",
            user_id=uuid.uuid4(),
            role="Admin",
        )


def test_ask_service_enforces_rate_limit() -> None:
    now = [1000.0]
    limiter = InMemoryRateLimiter(
        max_requests=1,
        window_seconds=60,
        clock=lambda: now[0],
    )
    provider = FakeLLMProvider(
        [
            AskSQLOutput(
                sql="SELECT customer_state AS state FROM customers WHERE customer_id = 'c1'"
            )
        ]
    )
    service = _build_service(provider, rate_limiter=limiter)
    user_id = uuid.uuid4()

    first = service.answer(
        question="State of customer c1",
        conversation_id="chat-rate",
        user_id=user_id,
        role="Admin",
    )
    assert first.rows == [["SP"]]

    with pytest.raises(RateLimitExceededError) as exc_info:
        service.answer(
            question="State of customer c2",
            conversation_id="chat-rate",
            user_id=user_id,
            role="Admin",
        )
    assert exc_info.value.retry_after_seconds > 0
    assert len(provider.calls) == 1

    now[0] = 1061.0
    provider._responses.append(
        AskSQLOutput(
            sql="SELECT customer_state AS state FROM customers WHERE customer_id = 'c2'"
        )
    )
    second = service.answer(
        question="State of customer c2",
        conversation_id="chat-rate",
        user_id=user_id,
        role="Admin",
    )
    assert second.rows == [["SP"]]


def test_require_ask_user_validates_verified_role() -> None:
    verified = ClerkUser(
        user_id=uuid.UUID("5c8f0f5f-4a2f-4d6c-9e6e-23fc1d8d3a11"),
        clerk_user_id="user_analyst",
        role="analyst",
    )
    user = require_ask_user(user=verified)
    assert isinstance(user, ClerkUser)
    assert user.user_id == uuid.UUID("5c8f0f5f-4a2f-4d6c-9e6e-23fc1d8d3a11")
    assert user.role == "Analyst"

    with pytest.raises(Exception) as role_exc:
        require_ask_user(
            user=ClerkUser(user_id=uuid.uuid4(), clerk_user_id="user_guest", role="Guest")
        )
    assert getattr(role_exc.value, "status_code", None) == 403


def test_ask_service_enforces_role_table_permissions() -> None:
    provider = FakeLLMProvider([AskSQLOutput(sql="SELECT customer_id FROM customers")])
    service = _build_service(provider)
    service._role_table_permissions = {
        "viewer": frozenset({"secret_table"}),
        "member": frozenset({"orders"}),
    }
    with pytest.raises(AskPermissionError):
        service.answer(
            question="Show all customer ids",
            conversation_id="chat-role",
            user_id=uuid.uuid4(),
            role="Viewer",
        )
    assert provider.calls == []
    allowed_provider = FakeLLMProvider([AskSQLOutput(sql="SELECT order_id FROM orders")])
    allowed_service = _build_service(allowed_provider)
    allowed_service._role_table_permissions = {"viewer": frozenset({"orders"})}
    response = allowed_service.answer(
        question="Show one order id",
        conversation_id="chat-role-allowed",
        user_id=uuid.uuid4(),
        role="Viewer",
    )
    assert response.verified is True
    assert "TABLE: orders" in allowed_provider.calls[0]["user_prompt"]
    assert "TABLE: customers" not in allowed_provider.calls[0]["user_prompt"]


def test_ask_history_store_persists_turns_per_user() -> None:
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {"app": None}},
    )
    AppBase.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    user_a = uuid.uuid4()
    user_b = uuid.uuid4()
    response = AskResponse(
        type="answer",
        answer="Total revenue is 120.",
        sql="SELECT SUM(payment_value) AS revenue FROM order_payments",
        columns=["revenue"],
        rows=[[120]],
        row_count=1,
        duration_ms=12.5,
        verified=True,
        chart=None,
        error=None,
    )
    try:
        with session_factory() as db:
            store = AskHistoryStore(db)
            store.save_turn(
                user_id=user_a,
                conversation_id="chat-1",
                question="Total revenue?",
                response=response,
            )
            store.save_turn(
                user_id=user_a,
                conversation_id="chat-1",
                question="And last month?",
                response=response,
            )
            store.save_turn(
                user_id=user_b,
                conversation_id="chat-1",
                question="User B revenue?",
                response=response,
            )

            conversations = db.query(Conversation).all()
            assert len(conversations) == 2
            conv_a = db.get(Conversation, ask_conversation_uuid(user_a, "chat-1"))
            conv_b = db.get(Conversation, ask_conversation_uuid(user_b, "chat-1"))
            assert conv_a is not None and conv_a.user_id == user_a
            assert conv_b is not None and conv_b.user_id == user_b
            assert conv_a.id != conv_b.id

            messages_a = db.query(Message).filter_by(conversation_id=conv_a.id).all()
            messages_b = db.query(Message).filter_by(conversation_id=conv_b.id).all()
            assert len(messages_a) == 4
            assert len(messages_b) == 2
            assert sum(1 for message in messages_a if message.role == "user") == 2
            assistant = [message for message in messages_a if message.role == "assistant"]
            assert len(assistant) == 2
            assert all(message.content == response.answer for message in assistant)
            assert all(message.metadata_json["sql"] == response.sql for message in assistant)

            db.add(
                Conversation(
                    id=ask_conversation_uuid(user_a, "hijack"),
                    user_id=user_b,
                    title="Owned by user B",
                    status="COMPLETED",
                )
            )
            db.commit()
            with pytest.raises(PermissionError):
                store.save_turn(
                    user_id=user_a,
                    conversation_id="hijack",
                    question="Hijack?",
                    response=response,
                )
            db.rollback()
    finally:
        AppBase.metadata.drop_all(engine)
        engine.dispose()


class _StubAskService:
    def __init__(self, result: AskResponse | Exception) -> None:
        self._result = result
        self.calls: list[dict[str, Any]] = []

    def answer(self, **kwargs: Any) -> AskResponse:
        self.calls.append(kwargs)
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


ASK_USER = ClerkUser(
    user_id=uuid.UUID("5c8f0f5f-4a2f-4d6c-9e6e-23fc1d8d3a11"),
    clerk_user_id="user_test_ask",
    role="admin",
)


def _override_auth(user: ClerkUser = ASK_USER) -> None:
    app.dependency_overrides[get_current_user] = lambda: user


def test_ask_route_auth_and_response_contract() -> None:
    payload = {"question": "Revenue last 30 days", "conversationId": "chat-1"}

    with TestClient(app) as client:
        missing = client.post("/api/ask", json=payload)
        assert missing.status_code == 401
        assert missing.headers.get("WWW-Authenticate") == "Bearer"

        spoofed = client.post(
            "/api/ask",
            json=payload,
            headers={"X-User-Id": str(ASK_USER.user_id), "X-User-Role": "Admin"},
        )
        assert spoofed.status_code == 401

        _override_auth(ClerkUser(user_id=uuid.uuid4(), clerk_user_id="user_guest", role="Guest"))
        try:
            bad_role = client.post("/api/ask", json=payload)
            assert bad_role.status_code == 403
        finally:
            app.dependency_overrides.pop(get_current_user, None)

        stub = _StubAskService(
            AskResponse(
                answer="Revenue last month was $48,200.",
                sql="SELECT 48200 AS revenue",
                columns=["revenue"],
                rows=[[48200]],
                row_count=1,
                duration_ms=310.0,
                verified=True,
                chart=None,
                error=None,
            )
        )
        _override_auth()
        app.dependency_overrides[get_ask_service] = lambda: stub
        try:
            ok = client.post("/api/ask", json=payload)
        finally:
            app.dependency_overrides.pop(get_ask_service, None)
            app.dependency_overrides.pop(get_current_user, None)

    assert ok.status_code == 200
    body = ok.json()
    assert body == {
        "type": "answer",
        "answer": "Revenue last month was $48,200.",
        "message": "",
        "sql": "SELECT 48200 AS revenue",
        "columns": ["revenue"],
        "rows": [[48200]],
        "rowCount": 1,
        "durationMs": 310.0,
        "verified": True,
        "chart": None,
        "questions": [],
        "error": None,
    }
    assert stub.calls[0]["question"] == "Revenue last 30 days"
    assert stub.calls[0]["conversation_id"] == "chat-1"
    assert stub.calls[0]["role"] == "Admin"
    assert stub.calls[0]["user_id"] == ASK_USER.user_id


def test_ask_route_returns_clarification_contract_and_forwards_answers() -> None:
    stub = _StubAskService(
        AskResponse(
            type="clarification",
            answer=DEFAULT_CLARIFICATION_MESSAGE,
            message=DEFAULT_CLARIFICATION_MESSAGE,
            questions=[
                AskClarificationQuestion(
                    id="period",
                    label="Which period?",
                    options=["Last 7 days", "Last 30 days"],
                    multiple=False,
                )
            ],
        )
    )
    payload = {
        "question": "Show me sales performance",
        "conversationId": "chat-1",
        "clarificationAnswers": {"period": "Last 30 days"},
        "history": [{"role": "user", "content": "Hello"}],
    }

    with TestClient(app) as client:
        _override_auth()
        app.dependency_overrides[get_ask_service] = lambda: stub
        try:
            response = client.post("/api/ask", json=payload)
        finally:
            app.dependency_overrides.pop(get_ask_service, None)
            app.dependency_overrides.pop(get_current_user, None)

    assert response.status_code == 200
    body = response.json()
    assert body["type"] == "clarification"
    assert body["message"] == DEFAULT_CLARIFICATION_MESSAGE
    assert body["questions"] == [
        {
            "id": "period",
            "label": "Which period?",
            "options": ["Last 7 days", "Last 30 days"],
            "multiple": False,
        }
    ]
    assert stub.calls[0]["clarification_answers"] == {"period": "Last 30 days"}
    assert stub.calls[0]["history"][0].role == "user"
    assert stub.calls[0]["history"][0].content == "Hello"


def test_ask_route_maps_errors_to_friendly_statuses() -> None:
    payload = {"question": "Bad question", "conversationId": "chat-1"}

    with TestClient(app) as client:
        cases: list[tuple[Exception, int, str]] = [
            (
                AskGenerationError("Could not generate a valid query"),
                422,
                "I could not find that in your data. Try rephrasing.",
            ),
            (
                AskPermissionError("Role cannot query tables"),
                403,
                "Your role is not permitted to query that data.",
            ),
            (
                LLMTimeoutError("Gemini timed out"),
                504,
                "The question took too long to answer. Please try rephrasing it or ask something simpler.",
            ),
            (
                RateLimitExceededError(12.3),
                429,
                "Too many questions right now. Please wait a moment and try again.",
            ),
        ]
        for exc, expected_status, expected_detail in cases:
            stub_holder = [_StubAskService(exc)]
            _override_auth()
            app.dependency_overrides[get_ask_service] = lambda: stub_holder[0]
            try:
                response = client.post("/api/ask", json=payload)
            finally:
                app.dependency_overrides.pop(get_ask_service, None)
                app.dependency_overrides.pop(get_current_user, None)
            assert response.status_code == expected_status
            body = response.json()
            assert body["detail"] == expected_detail
            assert "Traceback" not in str(body)
            if expected_status == 429:
                assert response.headers.get("Retry-After") == "13"
