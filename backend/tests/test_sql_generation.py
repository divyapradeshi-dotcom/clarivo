from __future__ import annotations

import math
import uuid
from datetime import datetime, timezone
from typing import Any

import pytest
from fastapi import HTTPException
from pydantic import BaseModel, ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import ClerkUser
from app.database.models import AppBase
from app.conversation.conversation_service import ConversationService
from app.intent.analyzer import IntentAnalyzer
from app.llm.base import LLMGenerationConfig, LLMProvider
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMResponseValidationError,
    LLMTimeoutError,
)
from app.main import app
from app.routes.sql import generate_sql
from app.schemas.clarification_models import ClarificationAnalyzeResponse, ClarificationQuestion
from app.schemas.intent_models import IntentAnalysis
from app.schemas.schema_models import (
    ColumnInfo,
    DatabaseSchema,
    ForeignKeyTarget,
    RelationshipInfo,
    TableInfo,
)
from app.schemas.sql_models import SQLGenerateRequest, SQLGenerationResponse
from app.sql.few_shot import select_relevant_few_shot_examples
from app.sql.generator_service import SQLGenerationFailedError, SQLGeneratorService
from app.sql.prompts import build_sql_generation_prompt
from app.sql.validator import SQLResponseValidator, SQLValidationError

_TEST_USER = ClerkUser(
    user_id=uuid.UUID("00000000-0000-4000-8000-000000000011"),
    clerk_user_id="user_sql_generation_test",
    role="Member",
)


def _sample_schema() -> DatabaseSchema:
    """Custom schema (deliberately not named customers/orders/sales) to verify zero hardcoding."""
    return DatabaseSchema(
        database="clarivo",
        schema_name="public",
        extracted_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        tables=[
            TableInfo(
                schema_name="public",
                table_name="merchants",
                description="Registered merchant accounts",
                primary_key=["merchant_id"],
                columns=[
                    ColumnInfo(name="merchant_id", data_type="integer", is_nullable=False, is_primary_key=True),
                    ColumnInfo(name="merchant_name", data_type="text", is_nullable=False),
                    ColumnInfo(name="region", data_type="text", is_nullable=True),
                ],
            ),
            TableInfo(
                schema_name="public",
                table_name="transactions",
                description="Completed ledger transactions",
                primary_key=["txn_id"],
                columns=[
                    ColumnInfo(name="txn_id", data_type="integer", is_nullable=False, is_primary_key=True),
                    ColumnInfo(
                        name="merchant_id",
                        data_type="integer",
                        is_nullable=False,
                        is_foreign_key=True,
                        foreign_key_target=ForeignKeyTarget(
                            schema_name="public",
                            table_name="merchants",
                            column_name="merchant_id",
                        ),
                    ),
                    ColumnInfo(name="amount", data_type="numeric", is_nullable=False),
                    ColumnInfo(name="settled_at", data_type="timestamp with time zone", is_nullable=False),
                ],
            ),
        ],
        relationships=[
            RelationshipInfo(
                constraint_name="fk_txn_merchant",
                from_table="transactions",
                from_columns=["merchant_id"],
                to_schema="public",
                to_table="merchants",
                to_columns=["merchant_id"],
            )
        ],
    )


class SequenceLLMProvider(LLMProvider):
    """Mock LLMProvider returning scripted responses or raising scripted exceptions."""

    def __init__(self, outcomes: list[Any]) -> None:
        self._outcomes = list(outcomes)
        self.calls: list[dict[str, Any]] = []

    def generate_structured_output(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[BaseModel],
        config: LLMGenerationConfig | None = None,
    ) -> Any:
        self.calls.append(
            {
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
                "response_model": response_model,
                "config": config,
            }
        )
        if not self._outcomes:
            raise AssertionError("No more scripted outcomes in SequenceLLMProvider.")
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def _make_intent_analyzer(intent: str = "sql_query", explanation: str = "Valid SQL query.") -> IntentAnalyzer:
    provider = SequenceLLMProvider(
        [
            IntentAnalysis(
                intent=intent,  # type: ignore[arg-type]
                confidence=0.95,
                explanation=explanation,
                requires_database=(intent in ("sql_query", "schema_question")),
            )
        ]
    )
    return IntentAnalyzer(provider=provider, schema_provider=lambda _s: "TABLE: merchants")


def test_few_shot_examples_use_actual_schema():
    schema = _sample_schema()
    examples = select_relevant_few_shot_examples(
        question="Show total amount by merchant_name last month",
        schema=schema,
        has_date_filter=True,
        max_examples=3,
    )
    assert 1 <= len(examples) <= 3
    joined_sql = " ".join(ex.sql for ex in examples).lower()
    assert "transactions" in joined_sql or "merchants" in joined_sql
    assert "customers" not in joined_sql
    assert "orders" not in joined_sql


def test_prompt_includes_schema_and_resolved_date():
    schema = _sample_schema()
    prompt = build_sql_generation_prompt(
        original_question="Total amount last month",
        rewritten_question="Total transaction amount for last month",
        schema=schema,
    )
    assert "merchants" in prompt
    assert "transactions" in prompt
    assert "settled_at" in prompt
    assert "Total transaction amount for last month" in prompt


def test_prompt_accepts_dict_conversation_messages():
    prompt = build_sql_generation_prompt(
        original_question="Total amount last month",
        schema=_sample_schema(),
        conversation_messages=[
            {"role": "user", "content": "show sales"},
            {"role": "assistant", "content": "Which metric?"},
        ],
    )
    assert "- user: show sales" in prompt
    assert "- assistant: Which metric?" in prompt


@pytest.mark.parametrize(
    "sql,tables,cols,params",
    [
        (
            "SELECT merchant_id, merchant_name, region FROM merchants LIMIT 10;",
            ["merchants"],
            ["merchants.merchant_id", "merchants.merchant_name", "merchants.region"],
            {},
        ),
        (
            "SELECT txn_id, amount FROM transactions WHERE amount > :min_amount;",
            ["transactions"],
            ["transactions.txn_id", "transactions.amount"],
            {"min_amount": 100},
        ),
        (
            "SELECT COUNT(*) AS cnt, SUM(amount) AS total_amount FROM transactions;",
            ["transactions"],
            ["transactions.amount"],
            {},
        ),
        (
            "SELECT m.merchant_name, SUM(t.amount) AS total FROM transactions t JOIN merchants m ON t.merchant_id = m.merchant_id GROUP BY m.merchant_name ORDER BY total DESC LIMIT :limit_val;",
            ["transactions", "merchants"],
            ["merchants.merchant_name", "transactions.amount", "transactions.merchant_id"],
            {"limit_val": 5},
        ),
        (
            "SELECT txn_id, amount FROM transactions WHERE settled_at >= :start_date AND settled_at < :end_date_exclusive;",
            ["transactions"],
            ["transactions.txn_id", "transactions.amount", "transactions.settled_at"],
            {"start_date": "2026-11-01", "end_date_exclusive": "2026-12-01"},
        ),
    ],
)
def test_sql_generation_valid_patterns(sql: str, tables: list[str], cols: list[str], params: dict[str, Any]):
    schema = _sample_schema()
    expected = SQLGenerationResponse(
        sql=sql,
        explanation="Valid query.",
        confidence=0.92,
        tables_used=tables,
        columns_used=cols,
        parameters=params,
        requires_clarification=False,
    )
    provider = SequenceLLMProvider([expected])
    service = SQLGeneratorService(
        provider=provider,
        schema_provider=lambda _s: schema,
        intent_analyzer=_make_intent_analyzer("sql_query"),
    )
    result = service.generate(question="Show me data", check_clarification=False)
    assert result.sql == sql
    assert result.tables_used == tables
    assert result.parameters == params


def test_validator_rejects_unknown_tables_columns_and_destructive_sql():
    schema = _sample_schema()
    validator = SQLResponseValidator()

    # Unknown table in tables_used
    with pytest.raises(SQLValidationError, match="Unknown table"):
        validator.validate(
            SQLGenerationResponse(
                sql="SELECT id FROM ghost_table;",
                explanation="Bad table.",
                confidence=0.8,
                tables_used=["ghost_table"],
                columns_used=[],
            ),
            schema,
        )

    # Unknown table directly in SQL even if tables_used is empty
    with pytest.raises(SQLValidationError, match="unknown table"):
        validator.validate(
            SQLGenerationResponse(
                sql="SELECT id FROM ghost_table;",
                explanation="Bad SQL table.",
                confidence=0.8,
                tables_used=[],
                columns_used=[],
            ),
            schema,
        )

    # Unknown column
    with pytest.raises(SQLValidationError, match="does not exist"):
        validator.validate(
            SQLGenerationResponse(
                sql="SELECT merchant_id FROM merchants;",
                explanation="Bad column.",
                confidence=0.8,
                tables_used=["merchants"],
                columns_used=["merchants.nonexistent_col"],
            ),
            schema,
        )

    # Destructive SQL
    with pytest.raises(SQLValidationError, match="SELECT"):
        validator.validate(
            SQLGenerationResponse(
                sql="DROP TABLE merchants;",
                explanation="Destructive.",
                confidence=0.9,
                tables_used=["merchants"],
            ),
            schema,
        )

    # Multiple statements
    with pytest.raises(SQLValidationError, match="Multiple SQL statements"):
        validator.validate(
            SQLGenerationResponse(
                sql="SELECT merchant_id FROM merchants; DELETE FROM merchants;",
                explanation="Multi-statement.",
                confidence=0.9,
                tables_used=["merchants"],
            ),
            schema,
        )


def test_pydantic_validation_rejects_empty_sql_and_invalid_confidence():
    with pytest.raises(ValidationError):
        SQLGenerationResponse(
            sql="   ",
            explanation="Empty SQL when clarification is false",
            confidence=0.9,
            requires_clarification=False,
        )

    with pytest.raises(ValidationError):
        SQLGenerationResponse(
            sql="SELECT 1;",
            explanation="Confidence > 1",
            confidence=1.5,
        )

    with pytest.raises(ValidationError):
        SQLGenerationResponse(
            sql="SELECT 1;",
            explanation="Confidence NaN",
            confidence=math.nan,
        )


def test_retry_after_validation_failure_succeeds_and_preserves_question():
    schema = _sample_schema()
    bad_response = SQLGenerationResponse(
        sql="SELECT id FROM nonexistent_orders;",
        explanation="Wrong table.",
        confidence=0.7,
        tables_used=["nonexistent_orders"],
        columns_used=[],
    )
    good_response = SQLGenerationResponse(
        sql="SELECT txn_id, amount FROM transactions;",
        explanation="Corrected to transactions.",
        confidence=0.95,
        tables_used=["transactions"],
        columns_used=["transactions.txn_id", "transactions.amount"],
    )
    provider = SequenceLLMProvider([bad_response, good_response])
    service = SQLGeneratorService(
        provider=provider,
        schema_provider=lambda _s: schema,
        intent_analyzer=_make_intent_analyzer("sql_query"),
        max_retries=2,
    )

    result = service.generate(question="Show all transactions", check_clarification=False)
    assert result.sql == "SELECT txn_id, amount FROM transactions;"
    assert len(provider.calls) == 2
    assert "ORIGINAL QUESTION:\nShow all transactions" in provider.calls[1]["user_prompt"]
    assert "PREVIOUS ATTEMPT VALIDATION FEEDBACK" in provider.calls[1]["user_prompt"]


def test_retry_after_malformed_structured_output_and_max_retry_limit():
    schema = _sample_schema()
    provider = SequenceLLMProvider(
        [
            LLMResponseValidationError("Malformed JSON 1"),
            LLMResponseValidationError("Malformed JSON 2"),
            LLMResponseValidationError("Malformed JSON 3"),
        ]
    )
    service = SQLGeneratorService(
        provider=provider,
        schema_provider=lambda _s: schema,
        intent_analyzer=_make_intent_analyzer("sql_query"),
        max_retries=2,
    )

    with pytest.raises(SQLGenerationFailedError, match="3 attempt"):
        service.generate(question="Show all merchants", check_clarification=False)
    assert len(provider.calls) == 3


def test_permanent_and_timeout_errors_are_not_retried_by_sql_loop():
    schema = _sample_schema()

    for exc_cls in (LLMAuthenticationError, LLMConfigurationError, LLMTimeoutError):
        provider = SequenceLLMProvider([exc_cls("error")])
        service = SQLGeneratorService(
            provider=provider,
            schema_provider=lambda _s: schema,
            intent_analyzer=_make_intent_analyzer("sql_query"),
            max_retries=2,
        )
        with pytest.raises(exc_cls):
            service.generate(question="Show merchants", check_clarification=False)
        assert len(provider.calls) == 1


def test_clarification_required_and_unsupported_requests():
    schema = _sample_schema()

    class StubClarificationService:
        def __init__(self, response: ClarificationAnalyzeResponse) -> None:
            self._response = response

        def analyze(self, **_kwargs: Any) -> ClarificationAnalyzeResponse:
            return self._response

    # Clarification required
    clarify_resp = ClarificationAnalyzeResponse(
        status="needs_clarification",
        needs_clarification=True,
        session_id="s1",
        questions=[ClarificationQuestion(id="q1", question="Which metric?", category="missing_metric")],
    )
    service = SQLGeneratorService(
        provider=SequenceLLMProvider([]),
        schema_provider=lambda _s: schema,
        intent_analyzer=_make_intent_analyzer("sql_query"),
        clarification_service=StubClarificationService(clarify_resp),  # type: ignore[arg-type]
    )
    res = service.generate(question="Show top merchants")
    assert res.requires_clarification is True
    assert res.sql == ""
    assert res.clarification_reason == "Which metric?"

    # Unsupported schema request
    unsupported_resp = ClarificationAnalyzeResponse(
        status="unsupported",
        needs_clarification=False,
        session_id="s2",
        unsupported_reason="Table 'payroll' does not exist in schema.",
    )
    service_unsup = SQLGeneratorService(
        provider=SequenceLLMProvider([]),
        schema_provider=lambda _s: schema,
        intent_analyzer=_make_intent_analyzer("sql_query"),
        clarification_service=StubClarificationService(unsupported_resp),  # type: ignore[arg-type]
    )
    res_unsup = service_unsup.generate(question="Show payroll salaries")
    assert res_unsup.requires_clarification is True
    assert res_unsup.sql == ""
    assert "payroll" in (res_unsup.clarification_reason or "")


def test_conversation_context_integration():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {"app": None}},
    )
    AppBase.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

    schema = _sample_schema()
    expected = SQLGenerationResponse(
        sql="SELECT merchant_id, SUM(amount) AS total FROM transactions WHERE settled_at >= :start_date AND settled_at < :end_date_exclusive GROUP BY merchant_id;",
        explanation="Sums transaction amounts for 2025.",
        confidence=0.95,
        tables_used=["transactions"],
        columns_used=["transactions.merchant_id", "transactions.amount", "transactions.settled_at"],
        parameters={"start_date": "2025-01-01", "end_date_exclusive": "2026-01-01"},
    )
    provider = SequenceLLMProvider([expected])

    with SessionLocal() as db:
        conv_service = ConversationService()
        created = conv_service.create_conversation(db, title="Merchant analysis")
        conv_service._slot_manager.upsert_slot(
            db,
            created.conversation_id,
            slot_name="year",
            slot_value="2025",
            source="user_input",
        )
        db.commit()

        sql_service = SQLGeneratorService(
            provider=provider,
            schema_provider=lambda _s: schema,
            intent_analyzer=_make_intent_analyzer("sql_query"),
            conversation_service=conv_service,
        )
        result = sql_service.generate(
            question="Show total amount by merchant",
            conversation_id=created.conversation_id,
            db=db,
            check_clarification=False,
        )
        assert result.sql == expected.sql
        assert "2025-01-01" in provider.calls[0]["user_prompt"]


def test_api_sql_generate_endpoint():
    route_paths = set(app.openapi()["paths"].keys())
    assert "/api/sql/generate" in route_paths

    schema = _sample_schema()
    expected = SQLGenerationResponse(
        sql="SELECT merchant_id, merchant_name FROM merchants LIMIT 5;",
        explanation="Returns 5 merchants.",
        confidence=0.96,
        tables_used=["merchants"],
        columns_used=["merchants.merchant_id", "merchants.merchant_name"],
        parameters={},
    )
    mock_service = SQLGeneratorService(
        provider=SequenceLLMProvider([expected]),
        schema_provider=lambda _s: schema,
        intent_analyzer=_make_intent_analyzer("sql_query"),
    )

    payload = SQLGenerateRequest(question="Show 5 merchants")
    result = generate_sql(payload=payload, db=None, user=_TEST_USER, service=mock_service)  # type: ignore[arg-type]
    assert result.sql == expected.sql
    assert result.requires_clarification is False

    # Empty question rejected by Pydantic request model
    with pytest.raises(ValidationError):
        SQLGenerateRequest(question="   ")

    # Timeout maps to 504
    timeout_service = SQLGeneratorService(
        provider=SequenceLLMProvider([LLMTimeoutError("timeout")]),
        schema_provider=lambda _s: schema,
        intent_analyzer=_make_intent_analyzer("sql_query"),
    )
    with pytest.raises(HTTPException) as exc_info:
        generate_sql(payload=payload, db=None, user=_TEST_USER, service=timeout_service)  # type: ignore[arg-type]
    assert exc_info.value.status_code == 504
