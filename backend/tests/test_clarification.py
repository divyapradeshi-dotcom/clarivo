from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.clarification import (
    ClarificationService,
    ClarificationSessionNotFoundError,
    DecisionEngine,
    EmptyClarificationInputError,
    InMemoryClarificationSessionStore,
    OptionGenerator,
    QuestionRewriter,
    SemanticLayer,
)
from app.llm.base import LLMGenerationConfig, LLMProvider
from app.llm.exceptions import (
    LLMConfigurationError,
    LLMRateLimitError,
    LLMResponseValidationError,
    LLMTimeoutError,
)
from app.main import app
from app.routes.clarification import (
    analyze_clarification,
    resolve_clarification,
)
from app.schemas.clarification_models import (
    BusinessDefinition,
    BusinessDefinitionsConfig,
    ClarificationAnalyzeRequest,
    ClarificationAnswer,
    ClarificationContext,
    ClarificationQuestion,
    ClarificationResolveRequest,
    LLMRewriteOutput,
    LLMSemanticAssessment,
)
from app.schemas.intent_models import IntentAnalysis
from app.schemas.schema_models import (
    ColumnInfo,
    DatabaseSchema,
    ForeignKeyTarget,
    RelationshipInfo,
    TableInfo,
)


def _build_olist_schema() -> DatabaseSchema:
    """Build a representative DatabaseSchema matching the Clarivo Olist PostgreSQL dataset."""
    return DatabaseSchema(
        database="clarivo",
        schema_name="public",
        extracted_at=datetime.now(timezone.utc),
        tables=[
            TableInfo(
                schema_name="public",
                table_name="customers",
                description="Order-level customer records",
                columns=[
                    ColumnInfo(name="customer_id", data_type="character varying", is_nullable=False, is_primary_key=True),
                    ColumnInfo(name="customer_unique_id", data_type="character varying", is_nullable=False),
                    ColumnInfo(name="customer_city", data_type="character varying", is_nullable=False),
                    ColumnInfo(name="customer_state", data_type="character varying", is_nullable=False),
                ],
                primary_key=["customer_id"],
            ),
            TableInfo(
                schema_name="public",
                table_name="orders",
                description="Customer orders and lifecycle timestamps",
                columns=[
                    ColumnInfo(name="order_id", data_type="character varying", is_nullable=False, is_primary_key=True),
                    ColumnInfo(
                        name="customer_id",
                        data_type="character varying",
                        is_nullable=False,
                        is_foreign_key=True,
                        foreign_key_target=ForeignKeyTarget(
                            schema_name="public", table_name="customers", column_name="customer_id"
                        ),
                    ),
                    ColumnInfo(name="order_status", data_type="character varying", is_nullable=False),
                    ColumnInfo(name="order_purchase_timestamp", data_type="timestamp without time zone", is_nullable=False),
                ],
                primary_key=["order_id"],
            ),
            TableInfo(
                schema_name="public",
                table_name="order_items",
                description="Line items per order with price and freight",
                columns=[
                    ColumnInfo(name="order_id", data_type="character varying", is_nullable=False, is_primary_key=True),
                    ColumnInfo(name="order_item_id", data_type="integer", is_nullable=False, is_primary_key=True),
                    ColumnInfo(name="product_id", data_type="character varying", is_nullable=False),
                    ColumnInfo(name="price", data_type="numeric(12,2)", is_nullable=False),
                    ColumnInfo(name="freight_value", data_type="numeric(12,2)", is_nullable=False),
                ],
                primary_key=["order_id", "order_item_id"],
            ),
            TableInfo(
                schema_name="public",
                table_name="order_payments",
                description="Payment transactions per order",
                columns=[
                    ColumnInfo(name="order_id", data_type="character varying", is_nullable=False, is_primary_key=True),
                    ColumnInfo(name="payment_sequential", data_type="integer", is_nullable=False, is_primary_key=True),
                    ColumnInfo(name="payment_type", data_type="character varying", is_nullable=False),
                    ColumnInfo(name="payment_value", data_type="numeric(12,2)", is_nullable=False),
                ],
                primary_key=["order_id", "payment_sequential"],
            ),
            TableInfo(
                schema_name="public",
                table_name="products",
                description="Product catalog",
                columns=[
                    ColumnInfo(name="product_id", data_type="character varying", is_nullable=False, is_primary_key=True),
                    ColumnInfo(name="product_category_name", data_type="character varying", is_nullable=True),
                ],
                primary_key=["product_id"],
            ),
        ],
        relationships=[
            RelationshipInfo(
                constraint_name="fk_orders_customer",
                from_table="orders",
                from_columns=["customer_id"],
                to_schema="public",
                to_table="customers",
                to_columns=["customer_id"],
            ),
            RelationshipInfo(
                constraint_name="fk_items_order",
                from_table="order_items",
                from_columns=["order_id"],
                to_schema="public",
                to_table="orders",
                to_columns=["order_id"],
            ),
            RelationshipInfo(
                constraint_name="fk_items_product",
                from_table="order_items",
                from_columns=["product_id"],
                to_schema="public",
                to_table="products",
                to_columns=["product_id"],
            ),
            RelationshipInfo(
                constraint_name="fk_payments_order",
                from_table="order_payments",
                from_columns=["order_id"],
                to_schema="public",
                to_table="orders",
                to_columns=["order_id"],
            ),
        ],
    )


def _extract_tag(text: str, tag: str) -> str:
    start = f"<{tag}>"
    end = f"</{tag}>"
    s_idx = text.index(start) + len(start)
    e_idx = text.index(end)
    return text[s_idx:e_idx].strip()


class _FakeGeminiClarificationProvider(LLMProvider):
    """Deterministic mocked Gemini provider supporting IntentAnalysis, LLMSemanticAssessment, and LLMRewriteOutput."""

    def __init__(self, *, error_to_raise: Exception | None = None) -> None:
        self.calls: list[dict] = []
        self.error_to_raise = error_to_raise

    def generate_structured_output(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type,
        config: LLMGenerationConfig | None = None,
    ):
        self.calls.append(
            {
                "response_model": response_model.__name__,
                "user_prompt": user_prompt,
                "config": config,
            }
        )
        if self.error_to_raise is not None:
            raise self.error_to_raise

        if response_model is IntentAnalysis:
            q = _extract_tag(user_prompt, "user_question").lower()
            if "delete all" in q or "drop table" in q:
                return IntentAnalysis(
                    intent="unsafe_request",
                    confidence=0.99,
                    explanation="Destructive SQL request.",
                    requires_database=False,
                )
            if "drop in order" in q:
                # Simulate an overly cautious intent classifier flagging harmless "drop" as unsafe
                return IntentAnalysis(
                    intent="unsafe_request",
                    confidence=0.65,
                    explanation="Mentioned the word drop.",
                    requires_database=True,
                )
            return IntentAnalysis(
                intent="sql_query",
                confidence=0.95,
                explanation="Database query request.",
                requires_database=True,
            )

        if response_model is LLMSemanticAssessment:
            q = _extract_tag(user_prompt, "user_question").lower()
            if "employee" in q or "salary" in q or "payroll" in q:
                return LLMSemanticAssessment(
                    is_supported=False,
                    unsupported_reason="No employee or payroll tables exist in the database schema.",
                    explanation="Requested entities are not in the schema.",
                )
            if "show me the sales" in q:
                return LLMSemanticAssessment(
                    is_supported=True,
                    ambiguous_terms=["sales"],
                    missing_elements=["missing_metric", "missing_grouping", "missing_time_period"],
                    candidate_questions=[
                        ClarificationQuestion(
                            id="metric",
                            question="What would you like to measure?",
                            options=[
                                "Total item price (order_items.price)",
                                "Total payment value (order_payments.payment_value)",
                                "Number of orders",
                                "Non-existent metric (fake_table.fake_col)",
                            ],
                            category="missing_metric",
                        ),
                        ClarificationQuestion(
                            id="grouping",
                            question="How would you like to group the results?",
                            options=["Overall total", "Monthly", "Product category-wise"],
                            category="missing_grouping",
                        ),
                        ClarificationQuestion(
                            id="time_period",
                            question="Which time period should be included?",
                            options=["Last 30 days", "All time"],
                            category="missing_time_period",
                        ),
                    ],
                    explanation="Sales metric, grouping, and time period are unspecified.",
                )
            if "best-selling product" in q:
                return LLMSemanticAssessment(
                    is_supported=True,
                    ambiguous_terms=["best-selling"],
                    missing_elements=["unclear_ranking"],
                    candidate_questions=[
                        ClarificationQuestion(
                            id="ranking_metric",
                            question="How should best-selling products be ranked?",
                            options=[
                                "Total revenue (order_items.price)",
                                "Units sold (count of order_items.order_item_id)",
                            ],
                            category="unclear_ranking",
                        )
                    ],
                    explanation="Ranking criterion for best-selling is ambiguous.",
                )
            return LLMSemanticAssessment(
                is_supported=True,
                explanation="The question is clear and maps directly to the schema.",
            )

        if response_model is LLMRewriteOutput:
            orig = _extract_tag(user_prompt, "original_question")
            answers_raw = _extract_tag(user_prompt, "clarification_answers")
            import json

            answers = json.loads(answers_raw)
            metric = answers.get("metric") or answers.get("ranking_metric")
            grouping = answers.get("grouping")
            time_range = answers.get("time_period")

            parts = [orig.rstrip(".")]
            resolved_metrics = []
            groupings = []
            if metric:
                parts.append(f"measuring {metric}")
                resolved_metrics.append(metric)
            if grouping:
                parts.append(f"grouped {grouping}")
                groupings.append(grouping)
            if time_range:
                parts.append(f"for {time_range}")

            return LLMRewriteOutput(
                rewritten_question=", ".join(parts) + ".",
                resolved_metrics=resolved_metrics,
                filters=[],
                grouping=groupings,
                time_range=time_range,
                remaining_ambiguities=[],
            )

        raise AssertionError(f"Unexpected response_model: {response_model}")


def _make_service(
    schema: DatabaseSchema | None = None,
    provider: LLMProvider | None = None,
    business_definitions: BusinessDefinitionsConfig | None = None,
) -> ClarificationService:
    active_schema = schema or _build_olist_schema()
    semantic_layer = SemanticLayer(
        schema_provider=lambda _s: active_schema,
        business_definitions=business_definitions,
    )
    return ClarificationService(
        provider=provider or _FakeGeminiClarificationProvider(),
        semantic_layer=semantic_layer,
        session_store=InMemoryClarificationSessionStore(),
    )


def test_clear_question_skips_clarification() -> None:
    service = _make_service()
    res = service.analyze(question="Count total orders by order_status in orders.")
    assert res.status == "clear"
    assert res.needs_clarification is False
    assert res.questions == []
    assert res.rewritten_question == "Count total orders by order_status in orders."


def test_ambiguous_question_triggers_clarification() -> None:
    service = _make_service()
    res = service.analyze(question="Show me the sales.")
    assert res.status == "needs_clarification"
    assert res.needs_clarification is True
    assert 1 <= len(res.questions) <= 2


def test_maximum_two_clarification_questions() -> None:
    service = _make_service()
    # Fake provider returns 3 candidate questions; DecisionEngine must cap at 2
    res = service.analyze(question="Show me the sales.")
    assert len(res.questions) == 2
    assert [q.id for q in res.questions] == ["metric", "grouping"]


def test_options_are_generated_and_grounded_in_actual_schema() -> None:
    service = _make_service()
    res = service.analyze(question="Show me the sales.")
    metric_q = next(q for q in res.questions if q.id == "metric")
    assert "Total item price (order_items.price)" in metric_q.options
    assert "Total payment value (order_payments.payment_value)" in metric_q.options
    # Hallucinated fake_table.fake_col option must be filtered out
    assert all("fake_table.fake_col" not in opt for opt in metric_q.options)


def test_unsupported_questions_are_identified() -> None:
    service = _make_service()
    res = service.analyze(question="What is the average employee salary by department?")
    assert res.status == "unsupported"
    assert res.needs_clarification is False
    assert res.unsupported_reason is not None
    assert "employee" in res.unsupported_reason.lower() or "payroll" in res.unsupported_reason.lower()


def test_user_answers_incorporated_and_original_intent_preserved() -> None:
    service = _make_service()
    analyze_res = service.analyze(question="Show me the sales.")
    resolve_res = service.resolve(
        session_id=analyze_res.session_id,
        answers=[
            ClarificationAnswer(question_id="metric", selected_option="Total item price (order_items.price)"),
            ClarificationAnswer(question_id="grouping", selected_option="Monthly"),
        ],
    )
    assert resolve_res.status == "clear"
    assert resolve_res.needs_clarification is False
    assert resolve_res.rewritten_question is not None
    assert "Show me the sales" in resolve_res.rewritten_question
    assert "order_items.price" in resolve_res.rewritten_question
    assert "Monthly" in resolve_res.rewritten_question
    assert resolve_res.resolved_metrics == ["Total item price (order_items.price)"]
    assert resolve_res.grouping == ["Monthly"]


def test_missing_answers_rejected_by_validation() -> None:
    with pytest.raises(ValidationError):
        ClarificationAnswer(question_id="metric", selected_option="  ", custom_input=None)

    service = _make_service()
    with pytest.raises(ClarificationSessionNotFoundError):
        service.resolve(
            session_id="non-existent-session",
            answers=[ClarificationAnswer(question_id="metric", selected_option="Number of orders")],
        )


def test_previously_answered_details_are_not_asked_again() -> None:
    store = InMemoryClarificationSessionStore()
    service = ClarificationService(
        provider=_FakeGeminiClarificationProvider(),
        semantic_layer=SemanticLayer(schema_provider=lambda _s: _build_olist_schema()),
        session_store=store,
    )
    first = service.analyze(question="Show me the sales.")
    assert [q.id for q in first.questions] == ["metric", "grouping"]

    # Simulate user answered "metric" and "grouping", then re-analyzes in same session
    ctx = store.get(first.session_id)
    assert ctx is not None
    ctx.answered_questions["metric"] = "Total item price (order_items.price)"
    ctx.answered_questions["grouping"] = "Monthly"
    store.save(ctx)

    second = service.analyze(question="Show me the sales.", session_id=first.session_id)
    asked_ids = [q.id for q in second.questions]
    assert "metric" not in asked_ids
    assert "grouping" not in asked_ids


def test_empty_questions_are_rejected() -> None:
    service = _make_service()
    with pytest.raises(EmptyClarificationInputError):
        service.analyze(question="   ")


@pytest.mark.parametrize(
    "exc",
    [
        LLMRateLimitError("Rate limit exceeded"),
        LLMTimeoutError("Timed out"),
        LLMConfigurationError("Missing API key"),
        LLMResponseValidationError("Invalid JSON"),
    ],
)
def test_llm_errors_are_handled(exc: Exception) -> None:
    service = _make_service(provider=_FakeGeminiClarificationProvider(error_to_raise=exc))
    with pytest.raises(type(exc)):
        service.analyze(question="Show me the sales.")


def test_schema_changes_reflected_after_refresh() -> None:
    current_schema = _build_olist_schema()
    semantic_layer = SemanticLayer(schema_provider=lambda _s: current_schema)

    ctx_before, inv_before = semantic_layer.analyze_question("Show me warehouse stock.")
    assert "warehouses" not in inv_before.tables_by_name

    # Refresh schema to include a new 'warehouses' table
    current_schema = DatabaseSchema(
        database="clarivo",
        schema_name="public",
        extracted_at=datetime.now(timezone.utc),
        tables=[
            *current_schema.tables,
            TableInfo(
                schema_name="public",
                table_name="warehouses",
                columns=[
                    ColumnInfo(name="warehouse_id", data_type="integer", is_nullable=False, is_primary_key=True),
                    ColumnInfo(name="stock_qty", data_type="integer", is_nullable=False),
                ],
                primary_key=["warehouse_id"],
            ),
        ],
        relationships=current_schema.relationships,
    )

    ctx_after, inv_after = semantic_layer.analyze_question("Show me warehouse stock.")
    assert "warehouses" in inv_after.tables_by_name
    assert any("warehouses" in m.mapped_tables for m in ctx_after.known_mappings)


def test_multiple_clarification_sessions_isolated() -> None:
    service = _make_service()
    s1 = service.analyze(question="Show me the sales.")
    s2 = service.analyze(question="What is the best-selling product?")

    assert s1.session_id != s2.session_id

    r1 = service.resolve(
        session_id=s1.session_id,
        answers=[ClarificationAnswer(question_id="metric", selected_option="Number of orders")],
    )
    r2 = service.resolve(
        session_id=s2.session_id,
        answers=[ClarificationAnswer(question_id="ranking_metric", selected_option="Units sold")],
    )

    assert "Show me the sales" in (r1.rewritten_question or "")
    assert "best-selling product" in (r2.rewritten_question or "")
    assert r1.resolved_metrics != r2.resolved_metrics


def test_non_sales_schema_supported_without_assuming_sales_tables() -> None:
    iot_schema = DatabaseSchema(
        database="iot_db",
        schema_name="public",
        extracted_at=datetime.now(timezone.utc),
        tables=[
            TableInfo(
                schema_name="public",
                table_name="sensors",
                columns=[
                    ColumnInfo(name="sensor_id", data_type="integer", is_nullable=False, is_primary_key=True),
                    ColumnInfo(name="location", data_type="character varying", is_nullable=False),
                ],
                primary_key=["sensor_id"],
            ),
            TableInfo(
                schema_name="public",
                table_name="readings",
                columns=[
                    ColumnInfo(name="reading_id", data_type="bigint", is_nullable=False, is_primary_key=True),
                    ColumnInfo(name="sensor_id", data_type="integer", is_nullable=False),
                    ColumnInfo(name="temperature_c", data_type="double precision", is_nullable=False),
                    ColumnInfo(name="recorded_at", data_type="timestamp without time zone", is_nullable=False),
                ],
                primary_key=["reading_id"],
            ),
        ],
        relationships=[],
    )
    service = _make_service(schema=iot_schema)
    res = service.analyze(question="Show average temperature_c by location from sensors and readings.")
    assert res.status == "clear"
    mapped_tables = {t for m in res.semantic_mappings for t in m.mapped_tables}
    assert {"sensors", "readings"}.issubset(mapped_tables)


def test_harmless_db_terminology_not_misclassified_unsafe() -> None:
    service = _make_service()
    res = service.analyze(question="Show me the drop in order volume by month.")
    assert res.status != "unsupported"


def test_explicit_business_definitions_provide_known_mapping() -> None:
    bdef = BusinessDefinitionsConfig(
        definitions={
            "gmv": BusinessDefinition(
                term="GMV",
                description="Gross Merchandise Value computed as SUM(order_items.price)",
                target_table="order_items",
                target_column="price",
                aggregation="SUM",
            )
        }
    )
    semantic_layer = SemanticLayer(
        schema_provider=lambda _s: _build_olist_schema(),
        business_definitions=bdef,
    )
    ctx, _ = semantic_layer.analyze_question("What is the monthly GMV?")
    gmv_mappings = [m for m in ctx.known_mappings if m.term == "GMV"]
    assert len(gmv_mappings) == 1
    assert gmv_mappings[0].confidence == "known"
    assert gmv_mappings[0].mapped_columns == ["order_items.price"]


def test_api_clarification_endpoints_work() -> None:
    openapi_paths = app.openapi()["paths"]
    assert "/api/clarification/analyze" in openapi_paths
    assert "/api/clarification/resolve" in openapi_paths

    service = _make_service()
    analyze_req = ClarificationAnalyzeRequest(question="Show me the sales.")
    data = analyze_clarification(payload=analyze_req, service=service)
    assert data.status == "needs_clarification"
    assert data.needs_clarification is True
    assert 1 <= len(data.questions) <= 2

    resolve_req = ClarificationResolveRequest(
        session_id=data.session_id,
        answers=[
            ClarificationAnswer(question_id="metric", selected_option="Total item price (order_items.price)"),
            ClarificationAnswer(question_id="grouping", selected_option="Monthly"),
        ],
    )
    rdata = resolve_clarification(payload=resolve_req, service=service)
    assert rdata.status == "clear"
    assert rdata.needs_clarification is False
    assert rdata.rewritten_question is not None
    assert "Monthly" in rdata.rewritten_question

    # Empty question rejected by Pydantic request model
    with pytest.raises(ValidationError):
        ClarificationAnalyzeRequest(question="   ")


def test_api_clarification_maps_llm_rate_limit_to_429() -> None:
    service = _make_service(
        provider=_FakeGeminiClarificationProvider(error_to_raise=LLMRateLimitError("Quota exceeded"))
    )
    with pytest.raises(HTTPException) as exc_info:
        analyze_clarification(
            payload=ClarificationAnalyzeRequest(question="Show me the sales."),
            service=service,
        )
    assert exc_info.value.status_code == 429
