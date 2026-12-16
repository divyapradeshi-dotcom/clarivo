from __future__ import annotations

import uuid

import pytest
from sqlalchemy.orm import Session

from app.conversation.conversation_service import ConversationService
from app.conversation.followup_analyzer import FollowUpAnalyzer
from app.clarification.clarification_service import (
    ClarificationService,
    InMemoryClarificationSessionStore,
)
from app.clarification.semantic_layer import SemanticLayer
from app.database.app_db import check_app_db, init_app_tables
from app.database.models import Conversation
from app.intent.analyzer import IntentAnalyzer
from app.schemas.clarification_models import BusinessDefinition, BusinessDefinitionsConfig
from app.schemas.conversation_models import ConversationState
from tests.test_conversation import FakeLLMProvider, _sample_schema


@pytest.mark.integration
def test_postgres_conversation_persistence_and_restart(app_db: Session) -> None:
    """Verify conversation, messages, state, and slots persist in PostgreSQL `app` schema."""
    if not check_app_db():
        pytest.skip("PostgreSQL app_db is not reachable in this environment.")

    init_app_tables()
    fake_llm = FakeLLMProvider()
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
        schema_provider=lambda _s: schema,
        business_definitions=business_config,
    )
    intent_analyzer = IntentAnalyzer(provider=fake_llm, schema_provider=lambda _s: "orders(order_id)")
    clar_service = ClarificationService(
        provider=fake_llm,
        semantic_layer=semantic_layer,
        intent_analyzer=intent_analyzer,
        session_store=InMemoryClarificationSessionStore(),
    )
    service = ConversationService(
        followup_analyzer=FollowUpAnalyzer(provider=fake_llm, intent_analyzer=intent_analyzer),
        clarification_service=clar_service,
    )

    conv_id: uuid.UUID | None = None
    try:
        created = service.create_conversation(app_db, title="PG Integration Test")
        conv_id = created.conversation_id

        resp = service.send_message(app_db, conv_id, message="Show total revenue for 2026")
        assert resp.state == ConversationState.READY
        assert resp.resolved_slots["year"].slot_value == 2026

        # Simulate backend restart with a fresh ConversationService
        restarted = ConversationService(
            followup_analyzer=FollowUpAnalyzer(provider=fake_llm, intent_analyzer=intent_analyzer),
            clarification_service=ClarificationService(
                provider=fake_llm,
                semantic_layer=semantic_layer,
                intent_analyzer=intent_analyzer,
                session_store=InMemoryClarificationSessionStore(),
            ),
        )
        history = restarted.get_conversation_history(app_db, conv_id)
        assert history.state == ConversationState.READY
        assert len(history.messages) == 2
        assert history.resolved_slots["year"].slot_value == 2026
    finally:
        if conv_id is not None:
            conv = app_db.get(Conversation, conv_id)
            if conv is not None:
                app_db.delete(conv)
                app_db.commit()
