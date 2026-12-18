from __future__ import annotations

import json
import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import ClerkUser
from app.clarification.clarification_service import (
    ClarificationService,
    InMemoryClarificationSessionStore,
)
from app.clarification.semantic_layer import SemanticLayer
from app.conversation.conversation_service import ConversationService
from app.conversation.followup_analyzer import FollowUpAnalyzer
from app.database.models import AppBase
from app.intent.analyzer import IntentAnalyzer
from app.llm.base import LLMGenerationConfig, LLMProvider
from app.llm.exceptions import LLMConfigurationError, LLMRateLimitError, LLMTimeoutError
from app.results.chart_selector import MAX_BAR_CATEGORIES, MAX_CHART_POINTS, ChartSelector
from app.results.formatter import ResultFormatter
from app.results.summary_generator import MAX_LLM_SAMPLE_ROWS, SummaryGenerator
from app.routes.conversation import send_message
from app.schemas.clarification_models import (
    BusinessDefinition,
    BusinessDefinitionsConfig,
    ClarificationQuestion,
    LLMRewriteOutput,
    LLMSemanticAssessment,
)
from app.schemas.conversation_models import (
    ConversationMessageRequest,
    ConversationState,
    FollowUpAnalysisOutput,
)
from app.schemas.intent_models import IntentAnalysis
from app.schemas.result_models import LLMSummaryOutput
from app.schemas.schema_models import ColumnInfo, DatabaseSchema, TableInfo
from app.schemas.sql_models import (
    SQLExecutionResult,
    SQLGenerationResponse,
    SQLValidationResult,
)
from app.sql.executor import SQLExecutionTimeoutError
from app.sql.generator_service import SQLGeneratorService

_TEST_USER = ClerkUser(
    user_id=uuid.UUID("00000000-0000-4000-8000-000000000010"),
    clerk_user_id="user_phase10_test",
    role="Member",
)


# ---------------------------------------------------------------------------
# 10.1 Result Formatter Tests
# ---------------------------------------------------------------------------


def test_result_formatter_handles_types_nulls_dates_decimals() -> None:
    formatter = ResultFormatter()
    exec_result = SQLExecutionResult(
        columns=[
            "id",
            "amount",
            "nan_val",
            "created_at",
            "order_date",
            "order_time",
            "elapsed",
            "is_paid",
            "note",
            "meta",
            "raw_bytes",
            "empty_col",
        ],
        rows=[
            {
                "id": uuid.UUID("11111111-1111-1111-1111-111111111111"),
                "amount": Decimal("1234.50"),
                "nan_val": Decimal("NaN"),
                "created_at": datetime(2026, 3, 15, 10, 30, 0, tzinfo=timezone.utc),
                "order_date": date(2026, 3, 15),
                "order_time": time(10, 30, 0),
                "elapsed": timedelta(seconds=42),
                "is_paid": True,
                "note": None,
                "meta": {"k": Decimal("10")},
                "raw_bytes": b"abc",
                "empty_col": None,
            }
        ],
        row_count=1,
        execution_time_ms=12.4,
        truncated=False,
        normalized_sql="SELECT 1",
    )

    formatted = formatter.format(exec_result)
    assert formatted.row_count == 1
    assert formatted.truncated is False
    assert formatted.metadata["execution_time_ms"] == 12.4
    assert formatted.metadata["normalized_sql"] == "SELECT 1"
    assert formatted.metadata["is_empty"] is False

    col_types = {c.name: c.data_type for c in formatted.columns}
    assert col_types["amount"] == "numeric"
    assert col_types["created_at"] == "datetime"
    assert col_types["order_date"] == "date"
    assert col_types["order_time"] == "time"
    assert col_types["is_paid"] == "boolean"
    assert col_types["meta"] == "json"
    assert col_types["raw_bytes"] == "binary"
    assert col_types["empty_col"] == "null"

    row = formatted.rows[0]
    assert row["id"] == "11111111-1111-1111-1111-111111111111"
    assert row["amount"] == 1234.5
    assert row["nan_val"] is None
    assert row["created_at"] == "2026-03-15T10:30:00+00:00"
    assert row["order_date"] == "2026-03-15"
    assert row["order_time"] == "10:30:00"
    assert row["elapsed"] == 42.0
    assert row["is_paid"] is True
    assert row["note"] is None
    assert row["meta"] == {"k": 10}
    assert row["raw_bytes"] == "YWJj"
    # Verify JSON serializability
    json.dumps(formatted.model_dump())


def test_result_formatter_empty_and_large_truncated_results() -> None:
    formatter = ResultFormatter()

    empty = formatter.format(
        SQLExecutionResult(columns=["a", "b"], rows=[], row_count=0, execution_time_ms=1.0)
    )
    assert empty.row_count == 0
    assert empty.rows == []
    assert empty.truncated is False
    assert empty.metadata["is_empty"] is True
    assert [c.data_type for c in empty.columns] == ["null", "null"]

    large_rows = [{"idx": i, "val": Decimal(i)} for i in range(150)]
    large = formatter.format(
        SQLExecutionResult(
            columns=["idx", "val"],
            rows=large_rows,
            row_count=150,
            execution_time_ms=5.0,
            truncated=False,
        ),
        max_rows=100,
    )
    assert large.row_count == 100
    assert len(large.rows) == 100
    assert large.truncated is True
    assert large.metadata["max_rows"] == 100


# ---------------------------------------------------------------------------
# 10.2 Chart and KPI Rules Tests
# ---------------------------------------------------------------------------


def test_chart_selector_kpi_single_numeric() -> None:
    formatter = ResultFormatter()
    selector = ChartSelector()

    formatted = formatter.format(
        SQLExecutionResult(
            columns=["total_revenue"],
            rows=[{"total_revenue": Decimal("45000.75")}],
            row_count=1,
            execution_time_ms=2.0,
        )
    )
    viz = selector.select(formatted, question="What is total revenue?")
    assert viz.chart_type == "kpi"
    assert viz.kpi is not None
    assert viz.kpi.value == 45000.75
    assert viz.kpi.unit == "currency"


def test_chart_selector_null_single_value_falls_back_to_table() -> None:
    formatter = ResultFormatter()
    selector = ChartSelector()

    formatted = formatter.format(
        SQLExecutionResult(
            columns=["total_revenue"],
            rows=[{"total_revenue": None}],
            row_count=1,
            execution_time_ms=1.0,
        )
    )
    viz = selector.select(formatted)
    assert viz.chart_type == "table"
    assert viz.kpi is None


def test_chart_selector_line_for_date_and_numeric_capped_at_50() -> None:
    formatter = ResultFormatter()
    selector = ChartSelector()

    rows = [
        {"order_date": date(2026, 1, 1) + timedelta(days=i), "revenue": float(i * 10)}
        for i in range(75)
    ]
    formatted = formatter.format(
        SQLExecutionResult(
            columns=["order_date", "revenue"],
            rows=rows,
            row_count=len(rows),
            execution_time_ms=4.0,
        )
    )
    viz = selector.select(formatted, question="Daily revenue trend")
    assert viz.chart_type == "line"
    assert viz.x_field == "order_date"
    assert viz.y_fields == ["revenue"]
    assert len(viz.series) == MAX_CHART_POINTS


def test_chart_selector_bar_for_categories_and_table_when_over_20() -> None:
    formatter = ResultFormatter()
    selector = ChartSelector()

    few_cats = [
        {"city": f"City_{i}", "revenue": float((20 - i) * 100)}
        for i in range(MAX_BAR_CATEGORIES)
    ]
    formatted_bar = formatter.format(
        SQLExecutionResult(
            columns=["city", "revenue"],
            rows=few_cats,
            row_count=len(few_cats),
            execution_time_ms=2.0,
        )
    )
    viz_bar = selector.select(formatted_bar, question="Revenue by city")
    assert viz_bar.chart_type == "bar"
    assert viz_bar.x_field == "city"
    assert viz_bar.y_fields == ["revenue"]
    assert len(viz_bar.series) == MAX_BAR_CATEGORIES
    assert viz_bar.series[0]["city"] == "City_0"

    too_many_cats = [
        {"city": f"City_{i}", "revenue": float(i)}
        for i in range(MAX_BAR_CATEGORIES + 5)
    ]
    formatted_table = formatter.format(
        SQLExecutionResult(
            columns=["city", "revenue"],
            rows=too_many_cats,
            row_count=len(too_many_cats),
            execution_time_ms=2.0,
        )
    )
    viz_table = selector.select(formatted_table)
    assert viz_table.chart_type == "table"
    assert viz_table.series == []


def test_chart_selector_empty_and_non_numeric_return_table() -> None:
    formatter = ResultFormatter()
    selector = ChartSelector()

    empty = formatter.format(
        SQLExecutionResult(columns=["city", "revenue"], rows=[], row_count=0, execution_time_ms=1.0)
    )
    assert selector.select(empty).chart_type == "table"

    text_only = formatter.format(
        SQLExecutionResult(
            columns=["customer_id", "city"],
            rows=[{"customer_id": "1", "city": "Pune"}, {"customer_id": "2", "city": "Mumbai"}],
            row_count=2,
            execution_time_ms=1.0,
        )
    )
    assert selector.select(text_only).chart_type == "table"


# ---------------------------------------------------------------------------
# 10.3 Summary Generator Tests
# ---------------------------------------------------------------------------


class MockSummaryLLM(LLMProvider):
    def __init__(self, *, error: Exception | None = None) -> None:
        self.calls: list[tuple[str, LLMGenerationConfig | None]] = []
        self.error = error

    def generate_structured_output(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[Any],
        config: LLMGenerationConfig | None = None,
    ) -> Any:
        self.calls.append((user_prompt, config))
        if self.error is not None:
            raise self.error
        return LLMSummaryOutput(
            summary="Revenue across 35 cities shows City_0 leading at 3,500.00.",
            key_findings=["City_0 is highest"],
            assumptions=["All-time data"],
        )


def test_summary_generator_deterministic_for_empty_single_and_error() -> None:
    llm = MockSummaryLLM()
    gen = SummaryGenerator(provider=llm)
    formatter = ResultFormatter()

    empty = formatter.format(
        SQLExecutionResult(columns=["total"], rows=[], row_count=0, execution_time_ms=1.0)
    )
    empty_sum = gen.generate(question="Total revenue?", formatted=empty)
    assert empty_sum.source == "deterministic"
    assert "No matching records" in empty_sum.summary
    assert any("No time filter" in a for a in empty_sum.assumptions)
    assert len(llm.calls) == 0

    single = formatter.format(
        SQLExecutionResult(
            columns=["total_revenue"],
            rows=[{"total_revenue": Decimal("999.50")}],
            row_count=1,
            execution_time_ms=1.0,
        )
    )
    single_sum = gen.generate(question="Total revenue?", formatted=single)
    assert single_sum.source == "deterministic"
    assert "999.50" in single_sum.summary
    assert len(llm.calls) == 0

    err_sum = gen.generate_error_summary(reason="Safe error")
    assert err_sum.source == "deterministic"
    assert err_sum.summary == "Safe error"
    assert len(llm.calls) == 0


def test_summary_generator_caps_sample_rows_and_filters_blocked_columns() -> None:
    llm = MockSummaryLLM()
    gen = SummaryGenerator(provider=llm)
    formatter = ResultFormatter()

    rows = [
        {"city": f"City_{i}", "revenue": float(i * 100), "password_hash": "secret", "ssn": "123"}
        for i in range(35)
    ]
    formatted = formatter.format(
        SQLExecutionResult(
            columns=["city", "revenue", "password_hash", "ssn"],
            rows=rows,
            row_count=35,
            execution_time_ms=3.0,
        )
    )
    res = gen.generate(
        question="Revenue by city",
        formatted=formatted,
        blocked_columns=["ssn"],
    )
    assert res.source == "gemini"
    assert len(llm.calls) == 1
    prompt, cfg = llm.calls[0]
    assert cfg is not None and cfg.timeout_seconds == 5.0
    assert "password_hash" not in prompt
    assert '"ssn"' not in prompt
    assert f'"sample_row_count": {MAX_LLM_SAMPLE_ROWS}' in prompt
    assert '"total_row_count": 35' in prompt


@pytest.mark.parametrize(
    "exc",
    [
        LLMRateLimitError("429 quota exceeded"),
        LLMConfigurationError("Missing GEMINI_API_KEY"),
        LLMTimeoutError("Timed out"),
        RuntimeError("Unexpected failure"),
    ],
)
def test_summary_generator_falls_back_on_llm_errors(exc: Exception) -> None:
    llm = MockSummaryLLM(error=exc)
    gen = SummaryGenerator(provider=llm)
    formatter = ResultFormatter()

    formatted = formatter.format(
        SQLExecutionResult(
            columns=["city", "revenue"],
            rows=[{"city": "Pune", "revenue": 200}, {"city": "Mumbai", "revenue": 100}],
            row_count=2,
            execution_time_ms=1.5,
        )
    )
    viz = ChartSelector().select(formatted)
    res = gen.generate(question="Revenue by city", formatted=formatted, visualization=viz)
    assert res.source == "deterministic"
    assert "Returned 2 rows" in res.summary
    assert "Pune" in res.summary
    assert any("No time filter" in a for a in res.assumptions)


# ---------------------------------------------------------------------------
# 10.4 End-to-End /messages Endpoint & Workflow Tests
# ---------------------------------------------------------------------------


class EndToEndFakeLLM(LLMProvider):
    def __init__(self) -> None:
        self.next_semantic: LLMSemanticAssessment | None = None
        self.next_sql: SQLGenerationResponse | None = None
        self.next_followup: FollowUpAnalysisOutput | None = None

    def generate_structured_output(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[Any],
        config: LLMGenerationConfig | None = None,
    ) -> Any:
        if response_model is IntentAnalysis:
            return IntentAnalysis(
                intent="sql_query",
                confidence=0.95,
                explanation="Analytical query.",
                requires_database=True,
            )
        if response_model is LLMSemanticAssessment:
            if self.next_semantic is not None:
                val = self.next_semantic
                self.next_semantic = None
                return val
            return LLMSemanticAssessment(is_supported=True, explanation="Clear.")
        if response_model is FollowUpAnalysisOutput:
            if self.next_followup is not None:
                val = self.next_followup
                self.next_followup = None
                return val
            return FollowUpAnalysisOutput(
                follow_up_type="initial_request",
                is_new_unrelated_request=False,
                extracted_slots={"metric": "total_revenue", "year": 2026},
                cleared_slots=[],
                rewritten_standalone_question="Show total revenue for 2026",
                explanation="Initial analytical question.",
            )
        if response_model is LLMRewriteOutput:
            return LLMRewriteOutput(
                rewritten_question="Show total revenue for 2026",
                resolved_metrics=["total_revenue"],
                filters=[],
                grouping=["city"],
                time_range=None,
                remaining_ambiguities=[],
            )
        if response_model is SQLGenerationResponse:
            if self.next_sql is not None:
                val = self.next_sql
                self.next_sql = None
                return val
            return SQLGenerationResponse(
                sql="SELECT customer_city, SUM(payment_value) AS total_revenue FROM orders GROUP BY customer_city",
                explanation="Sum payment_value by customer_city.",
                confidence=0.95,
                tables_used=["orders"],
                columns_used=["customer_city", "payment_value"],
            )
        if response_model is LLMSummaryOutput:
            return LLMSummaryOutput(
                summary="Pune leads total revenue at 1,200.00, followed by Mumbai at 800.00.",
                key_findings=["Pune is #1"],
                assumptions=["No time filter applied."],
            )
        raise AssertionError(f"Unexpected response_model: {response_model}")


class FakeExecutor:
    def __init__(
        self,
        *,
        validation_result: SQLValidationResult | None = None,
        exec_result: SQLExecutionResult | None = None,
        exec_error: Exception | None = None,
    ) -> None:
        self.validation_result = validation_result or SQLValidationResult(
            is_valid=True,
            normalized_sql="SELECT customer_city, SUM(payment_value) AS total_revenue FROM orders GROUP BY customer_city",
        )
        self.exec_result = exec_result or SQLExecutionResult(
            columns=["customer_city", "total_revenue"],
            rows=[
                {"customer_city": "Pune", "total_revenue": Decimal("1200.00")},
                {"customer_city": "Mumbai", "total_revenue": Decimal("800.00")},
            ],
            row_count=2,
            execution_time_ms=8.5,
        )
        self.exec_error = exec_error
        self.validate_calls: list[str] = []
        self.execute_calls: list[str] = []

    def validate(self, sql: str, *, schema_name: str = "public", allowlist: Any = None) -> SQLValidationResult:
        self.validate_calls.append(sql)
        return self.validation_result

    def execute(
        self,
        sql: str,
        *,
        schema_name: str = "public",
        parameters: dict[str, Any] | None = None,
        allowlist: Any = None,
    ) -> SQLExecutionResult:
        self.execute_calls.append(sql)
        if self.exec_error is not None:
            raise self.exec_error
        return self.exec_result


def _sample_schema() -> DatabaseSchema:
    return DatabaseSchema(
        database="clarivo_test",
        schema_name="public",
        extracted_at=datetime.now(timezone.utc),
        tables=[
            TableInfo(
                schema_name="public",
                table_name="orders",
                columns=[
                    ColumnInfo(name="order_id", data_type="text", is_nullable=False, is_primary_key=True),
                    ColumnInfo(name="order_purchase_timestamp", data_type="timestamp", is_nullable=True),
                    ColumnInfo(name="customer_city", data_type="text", is_nullable=True),
                    ColumnInfo(name="payment_value", data_type="numeric", is_nullable=True),
                ],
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
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    AppBase.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        AppBase.metadata.drop_all(bind=engine)
        engine.dispose()


def _build_e2e_service(
    llm: EndToEndFakeLLM,
    executor: FakeExecutor,
) -> ConversationService:
    schema = _sample_schema()
    semantic_layer = SemanticLayer(
        schema_provider=lambda _s: schema,
        business_definitions=BusinessDefinitionsConfig(
            definitions={
                "revenue": BusinessDefinition(
                    term="revenue",
                    description="Sum of payment_value",
                    target_table="orders",
                    target_column="payment_value",
                    aggregation="SUM",
                ),
                "total revenue": BusinessDefinition(
                    term="total revenue",
                    description="Sum of payment_value",
                    target_table="orders",
                    target_column="payment_value",
                    aggregation="SUM",
                ),
            }
        ),
    )
    intent_analyzer = IntentAnalyzer(
        provider=llm,
        schema_provider=lambda _s: "orders(order_id, customer_city, payment_value)",
    )
    clarification_service = ClarificationService(
        provider=llm,
        semantic_layer=semantic_layer,
        intent_analyzer=intent_analyzer,
        session_store=InMemoryClarificationSessionStore(),
    )
    followup_analyzer = FollowUpAnalyzer(
        provider=llm,
        intent_analyzer=intent_analyzer,
    )
    sql_generator = SQLGeneratorService(
        provider=llm,
        schema_provider=lambda _s: schema,
        intent_analyzer=intent_analyzer,
        clarification_service=clarification_service,
    )
    return ConversationService(
        followup_analyzer=followup_analyzer,
        clarification_service=clarification_service,
        sql_generator=sql_generator,
        sql_executor=executor,  # type: ignore[arg-type]
        summary_generator=SummaryGenerator(provider=llm),
        execute_pipeline=True,
    )


def test_e2e_messages_clear_question_returns_result_and_persists_preview(sqlite_db: Session) -> None:
    llm = EndToEndFakeLLM()
    executor = FakeExecutor()
    service = _build_e2e_service(llm, executor)

    conv = service.create_conversation(sqlite_db, title="Revenue")
    resp = send_message(
        conversation_id=conv.conversation_id,
        payload=ConversationMessageRequest(message="Show total revenue for 2026"),
        db=sqlite_db,
        user=_TEST_USER,
        service=service,
    )

    assert resp.type == "result"
    assert resp.state == ConversationState.COMPLETED
    assert resp.sql is not None and "SELECT customer_city" in resp.sql
    assert len(executor.validate_calls) == 1
    assert len(executor.execute_calls) == 1
    assert resp.result is not None and resp.result.row_count == 2
    assert resp.chart is not None and resp.chart.chart_type == "bar"
    assert resp.summary is not None and "Pune" in resp.summary
    assert len(resp.assumptions) >= 1

    history = service.get_conversation_history(sqlite_db, conv.conversation_id)
    assistant_msgs = [m for m in history.messages if m.role == "assistant"]
    assert len(assistant_msgs) == 1
    assert assistant_msgs[0].metadata["sql"] == resp.sql
    assert assistant_msgs[0].metadata["result_preview"]["row_count"] == 2


def test_e2e_messages_ambiguous_question_stops_at_clarification(sqlite_db: Session) -> None:
    llm = EndToEndFakeLLM()
    llm.next_semantic = LLMSemanticAssessment(
        is_supported=True,
        missing_elements=["missing_metric"],
        candidate_questions=[
            ClarificationQuestion(
                id="clarify_metric",
                question="Which metric would you like?",
                options=["Total revenue", "Order count"],
                category="missing_metric",
            )
        ],
        explanation="Ambiguous metric.",
    )
    executor = FakeExecutor()
    service = _build_e2e_service(llm, executor)

    conv = service.create_conversation(sqlite_db)
    resp = send_message(
        conversation_id=conv.conversation_id,
        payload=ConversationMessageRequest(message="Show performance by city"),
        db=sqlite_db,
        user=_TEST_USER,
        service=service,
    )

    assert resp.type == "clarification"
    assert resp.state == ConversationState.NEEDS_CLARIFICATION
    assert resp.pending_clarification is not None
    assert len(executor.validate_calls) == 0
    assert len(executor.execute_calls) == 0


def test_e2e_messages_validation_failure_returns_safe_error(sqlite_db: Session) -> None:
    llm = EndToEndFakeLLM()
    executor = FakeExecutor(
        validation_result=SQLValidationResult(
            is_valid=False,
            errors=["Table 'app.secret_users' is not allowlisted"],
        )
    )
    service = _build_e2e_service(llm, executor)

    conv = service.create_conversation(sqlite_db)
    resp = send_message(
        conversation_id=conv.conversation_id,
        payload=ConversationMessageRequest(message="Show total revenue for 2026"),
        db=sqlite_db,
        user=_TEST_USER,
        service=service,
    )

    assert resp.type == "error"
    assert resp.state == ConversationState.ERROR
    assert resp.error is not None
    assert "secret_users" not in resp.error
    assert len(executor.validate_calls) == 1
    assert len(executor.execute_calls) == 0


def test_e2e_messages_execution_error_returns_safe_error(sqlite_db: Session) -> None:
    llm = EndToEndFakeLLM()
    executor = FakeExecutor(
        exec_error=SQLExecutionTimeoutError("canceling statement due to statement timeout on orders_internal")
    )
    service = _build_e2e_service(llm, executor)

    conv = service.create_conversation(sqlite_db)
    resp = send_message(
        conversation_id=conv.conversation_id,
        payload=ConversationMessageRequest(message="Show total revenue for 2026"),
        db=sqlite_db,
        user=_TEST_USER,
        service=service,
    )

    assert resp.type == "error"
    assert resp.state == ConversationState.ERROR
    assert resp.error is not None
    assert "orders_internal" not in resp.error
    assert len(executor.execute_calls) == 1


def test_e2e_messages_empty_result_returns_table_and_deterministic_summary(sqlite_db: Session) -> None:
    llm = EndToEndFakeLLM()
    executor = FakeExecutor(
        exec_result=SQLExecutionResult(
            columns=["customer_city", "total_revenue"],
            rows=[],
            row_count=0,
            execution_time_ms=3.1,
        )
    )
    service = _build_e2e_service(llm, executor)

    conv = service.create_conversation(sqlite_db)
    resp = send_message(
        conversation_id=conv.conversation_id,
        payload=ConversationMessageRequest(message="Show total revenue for 2026"),
        db=sqlite_db,
        user=_TEST_USER,
        service=service,
    )

    assert resp.type == "result"
    assert resp.state == ConversationState.COMPLETED
    assert resp.result is not None and resp.result.row_count == 0
    assert resp.chart is not None and resp.chart.chart_type == "table"
    assert resp.summary is not None and "No matching records" in resp.summary
