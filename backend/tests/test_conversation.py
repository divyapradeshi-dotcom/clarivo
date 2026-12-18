from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import ClerkUser, get_current_user
from app.clarification.clarification_service import (
    ClarificationService,
    InMemoryClarificationSessionStore,
)
from app.clarification.semantic_layer import SemanticLayer
from app.conversation.conversation_service import (
    ConversationAccessDeniedError,
    ConversationService,
    sanitize_metadata,
)
from app.conversation.followup_analyzer import FollowUpAnalyzer
from app.conversation.slot_manager import SlotManager
from app.conversation.state_machine import (
    ConcurrentRequestError,
    ConversationStateMachine,
    InvalidStateTransitionError,
)
from app.database.app_db import get_app_db
from app.database.models import AppBase, ConversationStateRecord
from app.intent.analyzer import IntentAnalyzer
from app.llm.base import LLMGenerationConfig, LLMProvider
from app.main import app
from app.routes.conversation import get_conversation_service
from app.schemas.clarification_models import (
    BusinessDefinition,
    BusinessDefinitionsConfig,
    ClarificationAnswer,
    ClarificationQuestion,
    LLMRewriteOutput,
    LLMSemanticAssessment,
)
from app.schemas.conversation_models import ConversationState, FollowUpAnalysisOutput
from app.schemas.intent_models import IntentAnalysis
from app.schemas.schema_models import ColumnInfo, DatabaseSchema, TableInfo


class FakeLLMProvider(LLMProvider):
    """Deterministic mocked LLMProvider for Phase 7 unit & API tests."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []
        self.next_semantic_assessment: LLMSemanticAssessment | None = None
        self.next_followup: FollowUpAnalysisOutput | None = None
        self.next_intent: IntentAnalysis | None = None
        self.next_rewrite: LLMRewriteOutput | None = None

    def generate_structured_output(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[Any],
        config: LLMGenerationConfig | None = None,
    ) -> Any:
        self.calls.append((response_model.__name__, user_prompt))

        if response_model is IntentAnalysis:
            if self.next_intent is not None:
                res = self.next_intent
                self.next_intent = None
                return res
            lower = user_prompt.lower()
            if "machine learning" in lower or "hello" in lower:
                return IntentAnalysis(
                    intent="general_conversation",
                    confidence=0.95,
                    explanation="General non-database question.",
                    requires_database=False,
                )
            if "drop table" in lower:
                return IntentAnalysis(
                    intent="unsafe_request",
                    confidence=0.99,
                    explanation="Destructive SQL is not allowed.",
                    requires_database=False,
                )
            return IntentAnalysis(
                intent="sql_query",
                confidence=0.95,
                explanation="Analytical query.",
                requires_database=True,
            )

        if response_model is LLMSemanticAssessment:
            if self.next_semantic_assessment is not None:
                res = self.next_semantic_assessment
                self.next_semantic_assessment = None
                return res
            return LLMSemanticAssessment(
                is_supported=True,
                explanation="Query is clear.",
            )

        if response_model is LLMRewriteOutput:
            if self.next_rewrite is not None:
                res = self.next_rewrite
                self.next_rewrite = None
                return res
            return LLMRewriteOutput(
                rewritten_question="Show total revenue (SUM(payment_value)) for 2026.",
                resolved_metrics=["total_revenue"],
                filters=[],
                grouping=[],
                time_range="2026",
                remaining_ambiguities=[],
            )

        if response_model is FollowUpAnalysisOutput:
            if self.next_followup is not None:
                res = self.next_followup
                self.next_followup = None
                return res
            return FollowUpAnalysisOutput(
                follow_up_type="continuation",
                is_new_unrelated_request=False,
                extracted_slots={},
                cleared_slots=[],
                rewritten_standalone_question="Show total revenue for 2026 month-wise.",
                explanation="Follow-up continuation.",
            )

        raise AssertionError(f"Unexpected response_model: {response_model}")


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
                    ColumnInfo(name="customer_id", data_type="text", is_nullable=True),
                ],
            ),
            TableInfo(
                schema_name="public",
                table_name="order_payments",
                columns=[
                    ColumnInfo(name="order_id", data_type="text", is_nullable=False),
                    ColumnInfo(name="payment_value", data_type="numeric", is_nullable=True),
                ],
            ),
            TableInfo(
                schema_name="public",
                table_name="customers",
                columns=[
                    ColumnInfo(name="customer_id", data_type="text", is_nullable=False, is_primary_key=True),
                    ColumnInfo(name="customer_city", data_type="text", is_nullable=True),
                ],
            ),
        ],
        relationships=[],
    )


@pytest.fixture
def sqlite_session_factory():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {"app": None}},
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_conn, _conn_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    AppBase.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    try:
        yield SessionLocal
    finally:
        AppBase.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def db_session(sqlite_session_factory) -> Session:
    session = sqlite_session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def fake_llm() -> FakeLLMProvider:
    return FakeLLMProvider()


def _build_service(fake_llm: FakeLLMProvider) -> ConversationService:
    schema = _sample_schema()
    business_config = BusinessDefinitionsConfig(
        definitions={
            "revenue": BusinessDefinition(
                term="revenue",
                description="Total payment value",
                target_table="order_payments",
                target_column="payment_value",
                aggregation="SUM",
            ),
            "total revenue": BusinessDefinition(
                term="total revenue",
                description="Total payment value",
                target_table="order_payments",
                target_column="payment_value",
                aggregation="SUM",
            ),
        }
    )
    semantic_layer = SemanticLayer(
        schema_provider=lambda _schema: schema,
        business_definitions=business_config,
    )
    intent_analyzer = IntentAnalyzer(
        provider=fake_llm,
        schema_provider=lambda _schema: "orders(order_id, order_purchase_timestamp)\norder_payments(order_id, payment_value)",
    )
    clarification_service = ClarificationService(
        provider=fake_llm,
        semantic_layer=semantic_layer,
        intent_analyzer=intent_analyzer,
        session_store=InMemoryClarificationSessionStore(),
    )
    followup_analyzer = FollowUpAnalyzer(
        provider=fake_llm,
        intent_analyzer=intent_analyzer,
    )
    return ConversationService(
        followup_analyzer=followup_analyzer,
        clarification_service=clarification_service,
    )


@pytest.fixture
def conv_service(fake_llm: FakeLLMProvider) -> ConversationService:
    return _build_service(fake_llm)


@pytest.fixture
def api_client(sqlite_session_factory, conv_service: ConversationService):
    def _override_db():
        db = sqlite_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_app_db] = _override_db
    app.dependency_overrides[get_conversation_service] = lambda: conv_service
    app.dependency_overrides[get_current_user] = lambda: ClerkUser(
        user_id=uuid.UUID("00000000-0000-4000-8000-000000000002"),
        clerk_user_id="user_conversation_test",
        role="Member",
    )
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# 1-3: Creation, Message Persistence, History Retrieval
# ---------------------------------------------------------------------------


def test_create_conversation_and_retrieve_history(api_client: TestClient) -> None:
    create_resp = api_client.post("/api/conversations", json={"title": "Revenue Q1"})
    assert create_resp.status_code == 201
    created = create_resp.json()
    conv_id = created["conversation_id"]
    assert created["state"] == "NEW"
    assert created["title"] == "Revenue Q1"

    msg_resp = api_client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"message": "Show total revenue for 2026"},
    )
    assert msg_resp.status_code == 200
    msg_data = msg_resp.json()
    assert msg_data["state"] == "READY"
    assert msg_data["resolved_slots"]["year"]["slot_value"] == 2026

    hist_resp = api_client.get(f"/api/conversations/{conv_id}")
    assert hist_resp.status_code == 200
    hist = hist_resp.json()
    assert len(hist["messages"]) == 2
    assert hist["messages"][0]["role"] == "user"
    assert hist["messages"][1]["role"] == "assistant"
    assert hist["state"] == "READY"


# ---------------------------------------------------------------------------
# 4-6: State Machine Transitions & Restart Persistence
# ---------------------------------------------------------------------------


def test_valid_and_invalid_state_transitions(db_session: Session, conv_service: ConversationService) -> None:
    sm = ConversationStateMachine()
    conv = conv_service.create_conversation(db_session)
    cid = conv.conversation_id

    # Invalid: NEW -> READY directly
    with pytest.raises(InvalidStateTransitionError):
        sm.transition(db_session, cid, ConversationState.READY)

    # Valid: NEW -> ANALYZING -> READY -> PROCESSING -> COMPLETED -> ANALYZING
    req1 = uuid.uuid4()
    sm.acquire_request(db_session, cid, request_id=req1, target_state=ConversationState.ANALYZING)
    sm.transition(db_session, cid, ConversationState.READY, request_id=req1, release_lock=True)
    sm.transition(db_session, cid, ConversationState.PROCESSING)
    sm.transition(db_session, cid, ConversationState.COMPLETED)

    req2 = uuid.uuid4()
    sm.acquire_request(db_session, cid, request_id=req2, target_state=ConversationState.ANALYZING)
    sm.transition(db_session, cid, ConversationState.ERROR, request_id=req2, release_lock=True)

    # Valid: ERROR -> ANALYZING
    req3 = uuid.uuid4()
    rec = sm.acquire_request(db_session, cid, request_id=req3, target_state=ConversationState.ANALYZING)
    assert rec.current_state == "ANALYZING"


def test_state_persists_after_simulated_backend_restart(
    sqlite_session_factory,
    fake_llm: FakeLLMProvider,
) -> None:
    # Instance 1 before restart
    service1 = _build_service(fake_llm)
    with sqlite_session_factory() as db1:
        conv = service1.create_conversation(db1, title="Restart test")
        service1.send_message(
            db1,
            conv.conversation_id,
            message="Show total revenue for 2026",
        )

    # Instance 2 after simulated restart (fresh service & empty in-memory store)
    service2 = _build_service(fake_llm)
    with sqlite_session_factory() as db2:
        state_resp = service2.get_conversation_state(db2, conv.conversation_id)
        assert state_resp.state == ConversationState.READY
        assert state_resp.resolved_slots["year"].slot_value == 2026

        hist_resp = service2.get_conversation_history(db2, conv.conversation_id)
        assert len(hist_resp.messages) == 2


# ---------------------------------------------------------------------------
# 7-9: Slot Saving, Updating, Preserving Unrelated Slots
# ---------------------------------------------------------------------------


def test_slot_saving_updating_and_preserving(db_session: Session, conv_service: ConversationService) -> None:
    slot_mgr = SlotManager()
    conv = conv_service.create_conversation(db_session)
    cid = conv.conversation_id

    slot_mgr.upsert_many(
        db_session,
        cid,
        {"metric": "revenue", "year": 2026, "grouping": "month"},
        source="user_input",
        is_confirmed=True,
    )
    db_session.commit()

    # Update only year; metric and grouping must remain intact
    slot_mgr.upsert_slot(
        db_session,
        cid,
        slot_name="year",
        slot_value=2025,
        source="user_input",
        is_confirmed=True,
    )
    db_session.commit()

    slots = slot_mgr.get_slots(db_session, cid)
    assert slots["metric"].slot_value == "revenue"
    assert slots["year"].slot_value == 2025
    assert slots["grouping"].slot_value == "month"


# ---------------------------------------------------------------------------
# 10-11: Clarification Answers & Avoiding Repeated Clarification Questions
# ---------------------------------------------------------------------------


def test_clarification_flow_and_no_reasking(
    db_session: Session,
    fake_llm: FakeLLMProvider,
    conv_service: ConversationService,
) -> None:
    conv = conv_service.create_conversation(db_session)
    cid = conv.conversation_id

    # Turn 1: Ambiguous metric -> NEEDS_CLARIFICATION
    fake_llm.next_semantic_assessment = LLMSemanticAssessment(
        is_supported=True,
        missing_elements=["missing_metric"],
        candidate_questions=[
            ClarificationQuestion(
                id="clarify_metric",
                question="Which metric would you like to analyze?",
                options=["Total revenue", "Order count"],
                category="missing_metric",
            )
        ],
        explanation="Metric is ambiguous.",
    )
    resp1 = conv_service.send_message(db_session, cid, message="Show performance for 2026")
    assert resp1.state == ConversationState.NEEDS_CLARIFICATION
    assert resp1.pending_clarification is not None
    assert resp1.pending_clarification[0].id == "clarify_metric"

    # Turn 2: Resolve clarification -> READY (not COMPLETED!)
    resp2 = conv_service.resolve_clarifications(
        db_session,
        cid,
        answers=[
            ClarificationAnswer(
                question_id="clarify_metric",
                selected_option="Total revenue",
            )
        ],
    )
    assert resp2.state == ConversationState.READY
    assert resp2.resolved_slots["metric"].slot_value == "total_revenue"
    assert resp2.resolved_slots["metric"].source == "clarification_answer"

    # Turn 3: Follow-up "Show it month-wise." -> even if LLM suggests missing_metric again,
    # it must NOT be re-asked!
    fake_llm.next_followup = FollowUpAnalysisOutput(
        follow_up_type="continuation",
        is_new_unrelated_request=False,
        extracted_slots={"grouping": "month"},
        cleared_slots=[],
        rewritten_standalone_question="Show total revenue for 2026 month-wise.",
        explanation="Added monthly grouping.",
    )
    fake_llm.next_semantic_assessment = LLMSemanticAssessment(
        is_supported=True,
        missing_elements=["missing_metric"],
        candidate_questions=[
            ClarificationQuestion(
                id="clarify_metric",
                question="Which metric would you like to analyze?",
                options=["Total revenue", "Order count"],
                category="missing_metric",
            )
        ],
        explanation="Metric check.",
    )
    resp3 = conv_service.send_message(db_session, cid, message="Show it month-wise.")
    assert resp3.state == ConversationState.READY
    assert resp3.pending_clarification is None
    assert resp3.resolved_slots["grouping"].slot_value == "month"
    assert resp3.resolved_slots["year"].slot_value == 2026


# ---------------------------------------------------------------------------
# 12-17: Follow-up Types (Pronouns, Year, Filter, Sorting, Limit, Unrelated)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("followup_msg", "followup_type", "expected_slots", "expected_preserved_year"),
    [
        (
            "Show it month-wise.",
            "continuation",
            {"grouping": "month"},
            2026,
        ),
        (
            "What about 2025?",
            "modification",
            {"year": 2025},
            2025,
        ),
        (
            "Only show Pune.",
            "additional_filter",
            {"filter": ["Pune"]},
            2026,
        ),
        (
            "Sort descending.",
            "sorting_change",
            {"sorting": "desc"},
            2026,
        ),
        (
            "Show top 10 instead.",
            "limit_change",
            {"limit": 10},
            2026,
        ),
    ],
)
def test_followup_variants(
    db_session: Session,
    fake_llm: FakeLLMProvider,
    conv_service: ConversationService,
    followup_msg: str,
    followup_type: str,
    expected_slots: dict[str, Any],
    expected_preserved_year: int,
) -> None:
    conv = conv_service.create_conversation(db_session)
    cid = conv.conversation_id

    conv_service.send_message(db_session, cid, message="Show total revenue for 2026")

    fake_llm.next_followup = FollowUpAnalysisOutput(
        follow_up_type=followup_type,  # type: ignore[arg-type]
        is_new_unrelated_request=False,
        extracted_slots=expected_slots,
        cleared_slots=[],
        rewritten_standalone_question=f"Show total revenue: {followup_msg}",
        explanation="Follow-up update.",
    )
    resp = conv_service.send_message(db_session, cid, message=followup_msg)
    assert resp.state == ConversationState.READY
    assert resp.follow_up_type == followup_type
    assert resp.resolved_slots["year"].slot_value == expected_preserved_year
    for k, v in expected_slots.items():
        assert resp.resolved_slots[k].slot_value == v


def test_unrelated_new_question_does_not_inherit_slots(
    db_session: Session,
    conv_service: ConversationService,
) -> None:
    conv = conv_service.create_conversation(db_session)
    cid = conv.conversation_id

    r1 = conv_service.send_message(db_session, cid, message="Show total revenue for 2026")
    assert r1.resolved_slots["year"].slot_value == 2026

    r2 = conv_service.send_message(db_session, cid, message="Explain what machine learning is.")
    assert r2.follow_up_type == "new_unrelated_question"
    assert r2.resolved_slots == {}
    assert r2.state == ConversationState.READY


# ---------------------------------------------------------------------------
# 18-20: Empty Messages, Simultaneous Requests, Cross-Conversation Isolation & Ownership
# ---------------------------------------------------------------------------


def test_empty_message_rejected(api_client: TestClient) -> None:
    conv_id = api_client.post("/api/conversations", json={}).json()["conversation_id"]
    resp = api_client.post(f"/api/conversations/{conv_id}/messages", json={"message": "   "})
    assert resp.status_code == 422


def test_simultaneous_requests_prevented(
    db_session: Session,
    conv_service: ConversationService,
) -> None:
    conv = conv_service.create_conversation(db_session)
    cid = conv.conversation_id

    # Simulate an active in-flight request lock
    state_rec = db_session.query(ConversationStateRecord).filter_by(conversation_id=cid).one()
    state_rec.active_request_id = uuid.uuid4()
    state_rec.current_state = ConversationState.ANALYZING.value
    db_session.commit()

    with pytest.raises(ConcurrentRequestError):
        conv_service.send_message(db_session, cid, message="Show total revenue for 2026")


def test_cross_conversation_isolation_and_ownership(
    api_client: TestClient,
) -> None:
    user_a = uuid.uuid4()
    user_b = uuid.uuid4()

    def _as_user(user_id: uuid.UUID) -> None:
        app.dependency_overrides[get_current_user] = lambda: ClerkUser(
            user_id=user_id,
            clerk_user_id=f"user_{user_id}",
            role="Member",
        )

    _as_user(user_a)
    c1 = api_client.post(
        "/api/conversations",
        json={"title": "User A Conv", "user_id": str(uuid.uuid4())},
    ).json()["conversation_id"]
    _as_user(user_b)
    c2 = api_client.post(
        "/api/conversations",
        json={"title": "User B Conv"},
    ).json()["conversation_id"]

    _as_user(user_a)
    api_client.post(
        f"/api/conversations/{c1}/messages",
        json={"message": "Show total revenue for 2026"},
    )

    # User B cannot access User A's conversation
    _as_user(user_b)
    forbidden = api_client.get(f"/api/conversations/{c1}")
    assert forbidden.status_code == 403

    # Conversation 2 has no leaked slots from Conversation 1
    c2_state = api_client.get(
        f"/api/conversations/{c2}/state",
    ).json()
    assert c2_state["resolved_slots"] == {}


def test_sanitize_metadata_strips_secrets() -> None:
    dirty = {
        "request_id": "123",
        "gemini_api_key": "AIzaSecret",
        "nested": {"db_password": "secret", "safe": "ok"},
    }
    clean = sanitize_metadata(dirty)
    assert "gemini_api_key" not in clean
    assert "db_password" not in clean["nested"]
    assert clean["nested"]["safe"] == "ok"
