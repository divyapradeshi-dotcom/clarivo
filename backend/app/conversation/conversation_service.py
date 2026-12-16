from __future__ import annotations

import logging
import re
import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.clarification.clarification_service import (
    ClarificationService,
    InMemoryClarificationSessionStore,
)
from app.conversation.followup_analyzer import FollowUpAnalyzer
from app.conversation.slot_manager import SLOT_TO_AMBIGUITY_CATEGORY, SlotManager
from app.conversation.state_machine import (
    ConcurrentRequestError,
    ConversationNotFoundError,
    ConversationStateMachine,
    InvalidStateTransitionError,
)
from app.database.models import (
    ClarificationHistory,
    Conversation,
    ConversationStateRecord,
    Message,
    utc_now,
)
from app.results.chart_selector import ChartSelector
from app.results.formatter import ResultFormatter
from app.results.summary_generator import SummaryGenerator
from app.schemas.clarification_models import (
    ClarificationAnswer,
    ClarificationContext,
    ClarificationQuestion,
)
from app.schemas.conversation_models import (
    ClarificationRecordOut,
    ConversationCreateResponse,
    ConversationHistoryResponse,
    ConversationMessageResponse,
    ConversationState,
    ConversationStateResponse,
    FollowUpAnalysisOutput,
    FollowUpType,
    MessageOut,
    SlotData,
)
from app.sql.executor import SQLExecutionValidationError, SecureSQLExecutor

if TYPE_CHECKING:
    from app.sql.generator_service import SQLGeneratorService

logger = logging.getLogger(__name__)

_SAFE_PIPELINE_ERROR_MESSAGE = (
    "I couldn't process that query right now due to a validation or execution error. "
    "Please try rephrasing your question."
)

_SENSITIVE_KEY_RE = re.compile(
    r"(api_?key|password|passwd|secret|token|authorization|credential)",
    re.IGNORECASE,
)


class EmptyConversationMessageError(ValueError):
    """Raised when a conversation message is empty or whitespace-only."""


class ConversationAccessDeniedError(PermissionError):
    """Raised when a caller attempts to access another user's conversation."""


def sanitize_metadata(data: dict[str, Any] | None) -> dict[str, Any]:
    """Strip sensitive keys (API keys, passwords, tokens) before persisting metadata."""
    if not data:
        return {}
    cleaned: dict[str, Any] = {}
    for key, value in data.items():
        if _SENSITIVE_KEY_RE.search(str(key)):
            continue
        if isinstance(value, dict):
            cleaned[key] = sanitize_metadata(value)
        elif isinstance(value, list):
            cleaned[key] = [
                sanitize_metadata(item) if isinstance(item, dict) else item for item in value
            ]
        else:
            cleaned[key] = value
    return cleaned


class ConversationService:
    """Orchestrates persistent multi-turn conversations, state, slots, and clarification."""

    def __init__(
        self,
        *,
        state_machine: ConversationStateMachine | None = None,
        slot_manager: SlotManager | None = None,
        followup_analyzer: FollowUpAnalyzer | None = None,
        clarification_service: ClarificationService | None = None,
        sql_generator: SQLGeneratorService | None = None,
        sql_executor: SecureSQLExecutor | None = None,
        result_formatter: ResultFormatter | None = None,
        chart_selector: ChartSelector | None = None,
        summary_generator: SummaryGenerator | None = None,
        execute_pipeline: bool = False,
    ) -> None:
        self._state_machine = state_machine or ConversationStateMachine()
        self._slot_manager = slot_manager or SlotManager()
        self._followup_analyzer = followup_analyzer or FollowUpAnalyzer(
            slot_manager=self._slot_manager
        )
        self._clarification_service = clarification_service or ClarificationService(
            session_store=InMemoryClarificationSessionStore()
        )
        self._sql_generator = sql_generator
        self._sql_executor = sql_executor
        self._result_formatter = result_formatter or ResultFormatter()
        self._chart_selector = chart_selector or ChartSelector()
        self._summary_generator = summary_generator or SummaryGenerator()
        self._execute_pipeline = bool(
            execute_pipeline or sql_generator is not None or sql_executor is not None
        )

    def _get_sql_generator(self) -> SQLGeneratorService:
        if self._sql_generator is None:
            from app.sql.generator_service import SQLGeneratorService

            self._sql_generator = SQLGeneratorService(
                clarification_service=self._clarification_service,
                conversation_service=self,
            )
        return self._sql_generator

    def _get_sql_executor(self) -> SecureSQLExecutor:
        if self._sql_executor is None:
            self._sql_executor = SecureSQLExecutor()
        return self._sql_executor

    def create_conversation(
        self,
        db: Session,
        *,
        user_id: uuid.UUID | None = None,
        title: str | None = None,
    ) -> ConversationCreateResponse:
        """Create a new conversation and its initial NEW state record atomically."""
        now = utc_now()
        conv = Conversation(
            user_id=user_id,
            title=title,
            status=ConversationState.NEW.value,
            created_at=now,
            updated_at=now,
        )
        db.add(conv)
        db.flush()

        state_record = ConversationStateRecord(
            conversation_id=conv.id,
            current_state=ConversationState.NEW.value,
            pending_clarification=None,
            active_request_id=None,
            version=1,
            updated_at=now,
        )
        db.add(state_record)
        db.commit()
        db.refresh(conv)

        return ConversationCreateResponse(
            conversation_id=conv.id,
            user_id=conv.user_id,
            title=conv.title,
            state=ConversationState.NEW,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
        )

    def get_conversation_history(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        *,
        user_id: uuid.UUID | None = None,
    ) -> ConversationHistoryResponse:
        """Retrieve persisted messages, resolved slots, clarification history, and state."""
        conv = self._load_and_authorize(db, conversation_id, user_id=user_id)
        state_rec = self._state_machine.get_state_record(db, conversation_id)
        slots = self._slot_manager.get_slots(db, conversation_id)

        msgs = (
            db.execute(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.created_at)
            )
            .scalars()
            .all()
        )
        clarifs = (
            db.execute(
                select(ClarificationHistory)
                .where(ClarificationHistory.conversation_id == conversation_id)
                .order_by(ClarificationHistory.created_at)
            )
            .scalars()
            .all()
        )

        return ConversationHistoryResponse(
            conversation_id=conv.id,
            user_id=conv.user_id,
            title=conv.title,
            state=ConversationState(state_rec.current_state),
            messages=[
                MessageOut(
                    id=m.id,
                    conversation_id=m.conversation_id,
                    role=m.role,  # type: ignore[arg-type]
                    content=m.content,
                    message_type=m.message_type,  # type: ignore[arg-type]
                    metadata=m.metadata_json or {},
                    created_at=m.created_at,
                )
                for m in msgs
            ],
            resolved_slots=slots,
            pending_clarification=self._deserialize_pending(state_rec.pending_clarification),
            clarification_history=[
                ClarificationRecordOut(
                    id=c.id,
                    question_id=c.question_id,
                    question_text=c.question_text,
                    options=list(c.options or []),
                    selected_answer=c.selected_answer,
                    status=c.status,  # type: ignore[arg-type]
                    created_at=c.created_at,
                    answered_at=c.answered_at,
                )
                for c in clarifs
            ],
            created_at=conv.created_at,
            updated_at=conv.updated_at,
        )

    def get_conversation_state(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        *,
        user_id: uuid.UUID | None = None,
    ) -> ConversationStateResponse:
        """Retrieve current persisted state and resolved slots."""
        self._load_and_authorize(db, conversation_id, user_id=user_id)
        state_rec = self._state_machine.get_state_record(db, conversation_id)
        slots = self._slot_manager.get_slots(db, conversation_id)
        return ConversationStateResponse(
            conversation_id=conversation_id,
            state=ConversationState(state_rec.current_state),
            pending_clarification=self._deserialize_pending(state_rec.pending_clarification),
            active_request_id=state_rec.active_request_id,
            resolved_slots=slots,
            updated_at=state_rec.updated_at,
        )

    def start_new_request(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        *,
        user_id: uuid.UUID | None = None,
        message: str | None = None,
        schema_name: str = "public",
        request_id: uuid.UUID | None = None,
    ) -> ConversationMessageResponse | ConversationStateResponse:
        """Reset slots/pending clarifications for an unrelated new request in an existing conversation."""
        self._load_and_authorize(db, conversation_id, user_id=user_id)
        self._slot_manager.clear_all_slots(db, conversation_id)

        state_rec = self._state_machine.get_state_record(db, conversation_id, for_update=True)
        if state_rec.active_request_id is not None:
            raise ConcurrentRequestError(
                f"Conversation '{conversation_id}' has an active request in progress."
            )

        state_rec.pending_clarification = None
        state_rec.updated_at = utc_now()
        self._persist_message(
            db,
            conversation_id=conversation_id,
            role="assistant",
            content="Context cleared. Ready for your new request.",
            message_type="system",
            metadata={"action": "new_request"},
        )
        db.commit()

        if message and message.strip():
            return self.send_message(
                db,
                conversation_id,
                message=message,
                user_id=user_id,
                schema_name=schema_name,
                request_id=request_id,
                start_new_request=True,
            )

        return self.get_conversation_state(db, conversation_id, user_id=user_id)

    def send_message(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        *,
        message: str,
        user_id: uuid.UUID | None = None,
        schema_name: str = "public",
        request_id: uuid.UUID | None = None,
        start_new_request: bool = False,
    ) -> ConversationMessageResponse:
        """Process a user message with full conversation context, slots, and state machine."""
        if not isinstance(message, str) or not message.strip():
            raise EmptyConversationMessageError("Message must not be empty or whitespace-only.")

        cleaned_message = message.strip()
        self._load_and_authorize(db, conversation_id, user_id=user_id)

        req_id = request_id or uuid.uuid4()

        # Idempotent duplicate request check
        if request_id is not None:
            existing_reply = self._find_duplicate_response(db, conversation_id, request_id)
            if existing_reply is not None:
                return existing_reply

        # Atomically acquire lock and transition -> ANALYZING
        state_rec = self._state_machine.acquire_request(
            db,
            conversation_id,
            request_id=req_id,
            target_state=ConversationState.ANALYZING,
        )
        previous_pending = self._deserialize_pending(state_rec.pending_clarification)
        previous_state = (
            ConversationState.NEEDS_CLARIFICATION
            if previous_pending
            else ConversationState(state_rec.current_state)
        )
        db.commit()

        try:
            if start_new_request:
                self._slot_manager.clear_all_slots(db, conversation_id)

            existing_slots = self._slot_manager.get_slots(db, conversation_id)
            recent_messages = self._load_recent_messages(db, conversation_id, limit=6)

            followup, intent_result = self._followup_analyzer.analyze(
                message=cleaned_message,
                current_state=previous_state,
                resolved_slots=existing_slots,
                recent_messages=recent_messages,
                pending_clarification=previous_pending,
                schema_name=schema_name,
                start_new_request=start_new_request,
            )

            # Case 1: Explicit reset
            if followup.follow_up_type == "reset":
                self._persist_message(
                    db,
                    conversation_id=conversation_id,
                    role="user",
                    content=cleaned_message,
                    message_type="normal",
                    metadata={"request_id": str(req_id)},
                )
                self._slot_manager.clear_all_slots(db, conversation_id)
                assistant_text = "Conversation context has been reset. What would you like to ask?"
                self._persist_message(
                    db,
                    conversation_id=conversation_id,
                    role="assistant",
                    content=assistant_text,
                    message_type="system",
                    metadata={"request_id": str(req_id), "follow_up_type": "reset"},
                )
                self._state_machine.transition(
                    db,
                    conversation_id,
                    ConversationState.READY,
                    request_id=req_id,
                    clear_pending_clarification=True,
                    release_lock=True,
                )
                db.commit()
                return ConversationMessageResponse(
                    conversation_id=conversation_id,
                    assistant_response=assistant_text,
                    state=ConversationState.READY,
                    resolved_slots={},
                    pending_clarification=None,
                    follow_up_type="reset",
                    effective_question=cleaned_message,
                    intent=intent_result.intent if intent_result else None,
                    request_id=req_id,
                )

            # Case 2: User answered a pending clarification inline via /messages
            if followup.follow_up_type == "clarification_answer" and previous_pending:
                target_q = previous_pending[0]
                answers = [
                    ClarificationAnswer(
                        question_id=target_q.id,
                        custom_input=cleaned_message,
                    )
                ]
                return self._finish_clarification_resolution(
                    db,
                    conversation_id=conversation_id,
                    req_id=req_id,
                    user_message=cleaned_message,
                    answers=answers,
                    pending_questions=previous_pending,
                    schema_name=schema_name,
                    run_pipeline=self._execute_pipeline,
                )

            # Persist normal user message
            self._persist_message(
                db,
                conversation_id=conversation_id,
                role="user",
                content=cleaned_message,
                message_type="normal",
                metadata={"request_id": str(req_id)},
            )

            # Case 3: Unrelated general/unsafe question -> do NOT inherit prior DB slots
            if followup.is_new_unrelated_request:
                self._slot_manager.clear_all_slots(db, conversation_id)
                intent_name = intent_result.intent if intent_result else "general_conversation"
                if intent_name == "unsafe_request":
                    assistant_text = (
                        "I cannot process requests that modify data or bypass permissions. "
                        "Clarivo only supports read-only analytical queries."
                    )
                else:
                    assistant_text = (
                        f"This appears to be a standalone {intent_name.replace('_', ' ')} "
                        "unrelated to your previous query. I have kept it separate from prior filters."
                    )
                self._persist_message(
                    db,
                    conversation_id=conversation_id,
                    role="assistant",
                    content=assistant_text,
                    message_type="normal",
                    metadata={
                        "request_id": str(req_id),
                        "follow_up_type": followup.follow_up_type,
                        "intent": intent_name,
                    },
                )
                self._state_machine.transition(
                    db,
                    conversation_id,
                    ConversationState.READY,
                    request_id=req_id,
                    clear_pending_clarification=True,
                    release_lock=True,
                )
                db.commit()
                return ConversationMessageResponse(
                    type="error" if intent_name == "unsafe_request" else "result",
                    conversation_id=conversation_id,
                    assistant_response=assistant_text,
                    state=ConversationState.READY,
                    resolved_slots={},
                    pending_clarification=None,
                    follow_up_type=followup.follow_up_type,
                    effective_question=cleaned_message,
                    intent=intent_name,
                    request_id=req_id,
                    error=assistant_text if intent_name == "unsafe_request" else None,
                )

            # Case 4: Analytical query or follow-up -> update/merge slots deterministically
            if followup.cleared_slots:
                self._slot_manager.clear_slots(db, conversation_id, followup.cleared_slots)
            if followup.extracted_slots:
                self._slot_manager.upsert_many(
                    db,
                    conversation_id,
                    followup.extracted_slots,
                    confidence=0.95,
                    source="user_input",
                    is_confirmed=True,
                    merge_filters=(followup.follow_up_type == "additional_filter"),
                )

            updated_slots = self._slot_manager.get_slots(db, conversation_id)
            effective_question = followup.rewritten_standalone_question

            # Seed Phase 6 ClarificationService store from DB so we never re-ask resolved slots
            self._seed_clarification_store(
                db,
                conversation_id=conversation_id,
                question=effective_question,
                schema_name=schema_name,
                slots=updated_slots,
            )

            clarification_result = self._clarification_service.analyze(
                question=effective_question,
                schema_name=schema_name,
                session_id=str(conversation_id),
            )

            # Filter out any question whose category is already resolved in slots
            resolved_categories = self._slot_manager.resolved_ambiguity_categories(updated_slots)
            remaining_questions = [
                q
                for q in clarification_result.questions
                if q.category is None or q.category not in resolved_categories
            ]

            if clarification_result.status == "needs_clarification" and remaining_questions:
                pending_payload = {"questions": [q.model_dump() for q in remaining_questions]}
                for q in remaining_questions:
                    db.add(
                        ClarificationHistory(
                            conversation_id=conversation_id,
                            question_id=q.id,
                            question_text=q.question,
                            options=q.options,
                            status="pending",
                            created_at=utc_now(),
                        )
                    )
                assistant_text = self._format_clarification_prompt(remaining_questions)
                self._persist_message(
                    db,
                    conversation_id=conversation_id,
                    role="assistant",
                    content=assistant_text,
                    message_type="clarification",
                    metadata={
                        "request_id": str(req_id),
                        "follow_up_type": followup.follow_up_type,
                        "question_ids": [q.id for q in remaining_questions],
                    },
                )
                self._state_machine.transition(
                    db,
                    conversation_id,
                    ConversationState.NEEDS_CLARIFICATION,
                    request_id=req_id,
                    pending_clarification=pending_payload,
                    release_lock=True,
                )
                db.commit()
                return ConversationMessageResponse(
                    type="clarification",
                    conversation_id=conversation_id,
                    assistant_response=assistant_text,
                    state=ConversationState.NEEDS_CLARIFICATION,
                    resolved_slots=updated_slots,
                    pending_clarification=remaining_questions,
                    follow_up_type=followup.follow_up_type,
                    effective_question=effective_question,
                    intent=clarification_result.intent,
                    request_id=req_id,
                )

            if clarification_result.status == "unsupported":
                assistant_text = (
                    clarification_result.unsupported_reason
                    or "This request cannot be answered with the available schema."
                )
                self._persist_message(
                    db,
                    conversation_id=conversation_id,
                    role="assistant",
                    content=assistant_text,
                    message_type="normal",
                    metadata={
                        "request_id": str(req_id),
                        "follow_up_type": followup.follow_up_type,
                        "effective_question": effective_question,
                        "intent": clarification_result.intent,
                    },
                )
                self._state_machine.transition(
                    db,
                    conversation_id,
                    ConversationState.READY,
                    request_id=req_id,
                    clear_pending_clarification=True,
                    release_lock=True,
                )
                db.commit()
                return ConversationMessageResponse(
                    type="error",
                    conversation_id=conversation_id,
                    assistant_response=assistant_text,
                    state=ConversationState.READY,
                    resolved_slots=updated_slots,
                    pending_clarification=None,
                    follow_up_type=followup.follow_up_type,
                    effective_question=effective_question,
                    intent=clarification_result.intent,
                    request_id=req_id,
                    error=assistant_text,
                )

            if self._execute_pipeline:
                return self._execute_analytical_pipeline(
                    db,
                    conversation_id=conversation_id,
                    req_id=req_id,
                    effective_question=effective_question,
                    schema_name=schema_name,
                    updated_slots=updated_slots,
                    recent_messages=recent_messages,
                    follow_up_type=followup.follow_up_type,
                    intent=clarification_result.intent,
                )

            # Clear / Ready for next phase (when pipeline execution is not enabled)
            assistant_text = (
                f"Understood: \"{effective_question}\". "
                "Your request context is ready for query generation."
            )

            self._persist_message(
                db,
                conversation_id=conversation_id,
                role="assistant",
                content=assistant_text,
                message_type="normal",
                metadata={
                    "request_id": str(req_id),
                    "follow_up_type": followup.follow_up_type,
                    "effective_question": effective_question,
                    "intent": clarification_result.intent,
                },
            )
            self._state_machine.transition(
                db,
                conversation_id,
                ConversationState.READY,
                request_id=req_id,
                clear_pending_clarification=True,
                release_lock=True,
            )
            db.commit()
            return ConversationMessageResponse(
                conversation_id=conversation_id,
                assistant_response=assistant_text,
                state=ConversationState.READY,
                resolved_slots=updated_slots,
                pending_clarification=None,
                follow_up_type=followup.follow_up_type,
                effective_question=effective_question,
                intent=clarification_result.intent,
                request_id=req_id,
            )

        except Exception:
            db.rollback()
            try:
                self._state_machine.transition(
                    db,
                    conversation_id,
                    ConversationState.ERROR,
                    request_id=req_id,
                    release_lock=True,
                )
                db.commit()
            except (InvalidStateTransitionError, ConversationNotFoundError):
                self._state_machine.release_lock(db, conversation_id, request_id=req_id)
                db.commit()
            raise

    def resolve_clarifications(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        *,
        answers: list[ClarificationAnswer],
        user_id: uuid.UUID | None = None,
        schema_name: str = "public",
        request_id: uuid.UUID | None = None,
    ) -> ConversationMessageResponse:
        """Resolve pending clarification answers, update slots, and transition to READY or NEEDS_CLARIFICATION."""
        self._load_and_authorize(db, conversation_id, user_id=user_id)
        req_id = request_id or uuid.uuid4()

        if request_id is not None:
            existing_reply = self._find_duplicate_response(db, conversation_id, request_id)
            if existing_reply is not None:
                return existing_reply

        state_rec = self._state_machine.acquire_request(
            db,
            conversation_id,
            request_id=req_id,
            target_state=ConversationState.ANALYZING,
        )
        pending_questions = self._deserialize_pending(state_rec.pending_clarification) or []
        db.commit()

        try:
            answer_summary = ", ".join(f"{a.question_id}={a.resolved_value}" for a in answers)
            return self._finish_clarification_resolution(
                db,
                conversation_id=conversation_id,
                req_id=req_id,
                user_message=answer_summary,
                answers=answers,
                pending_questions=pending_questions,
                schema_name=schema_name,
                run_pipeline=self._execute_pipeline,
            )
        except Exception:
            db.rollback()
            try:
                self._state_machine.transition(
                    db,
                    conversation_id,
                    ConversationState.ERROR,
                    request_id=req_id,
                    release_lock=True,
                )
                db.commit()
            except (InvalidStateTransitionError, ConversationNotFoundError):
                self._state_machine.release_lock(db, conversation_id, request_id=req_id)
                db.commit()
            raise

    def _execute_analytical_pipeline(
        self,
        db: Session,
        *,
        conversation_id: uuid.UUID,
        req_id: uuid.UUID,
        effective_question: str,
        schema_name: str,
        updated_slots: dict[str, SlotData],
        recent_messages: list[MessageOut],
        follow_up_type: FollowUpType | None,
        intent: str | None,
    ) -> ConversationMessageResponse:
        """Run Phase 8 SQL generation, Phase 9 validation & execution, and Phase 10 result processing."""
        self._state_machine.transition(
            db,
            conversation_id,
            ConversationState.READY,
            request_id=req_id,
            clear_pending_clarification=True,
            release_lock=False,
        )
        self._state_machine.transition(
            db,
            conversation_id,
            ConversationState.PROCESSING,
            request_id=req_id,
            release_lock=False,
        )
        db.commit()

        try:
            sql_gen = self._get_sql_generator()
            sql_response = sql_gen.generate(
                question=effective_question,
                schema_name=schema_name,
                conversation_id=conversation_id,
                db=db,
                resolved_slots=updated_slots,
                conversation_messages=recent_messages,
                rewritten_question=effective_question,
                check_clarification=False,
            )
            if sql_response.requires_clarification or not sql_response.sql:
                raise SQLExecutionValidationError(
                    [sql_response.clarification_reason or "SQL generation could not produce a valid query."]
                )

            executor = self._get_sql_executor()
            validation = executor.validate(sql_response.sql, schema_name=schema_name)
            if not validation.is_valid:
                raise SQLExecutionValidationError(validation.errors)

            exec_result = executor.execute(
                sql_response.sql,
                schema_name=schema_name,
                parameters=sql_response.parameters,
            )

            formatted = self._result_formatter.format(exec_result)
            visualization = self._chart_selector.select(
                formatted,
                question=effective_question,
            )
            summary_result = self._summary_generator.generate(
                question=effective_question,
                formatted=formatted,
                visualization=visualization,
                resolved_slots=updated_slots,
                sql=sql_response.sql,
            )

            result_preview = {
                "columns": [c.model_dump() for c in formatted.columns],
                "row_count": formatted.row_count,
                "truncated": formatted.truncated,
                "sample_rows": formatted.rows[:5],
                "chart_type": visualization.chart_type,
            }
            self._persist_message(
                db,
                conversation_id=conversation_id,
                role="assistant",
                content=summary_result.summary,
                message_type="normal",
                metadata={
                    "request_id": str(req_id),
                    "follow_up_type": follow_up_type,
                    "effective_question": effective_question,
                    "intent": intent,
                    "sql": sql_response.sql,
                    "result_preview": result_preview,
                },
            )
            self._state_machine.transition(
                db,
                conversation_id,
                ConversationState.COMPLETED,
                request_id=req_id,
                clear_pending_clarification=True,
                release_lock=True,
            )
            db.commit()

            return ConversationMessageResponse(
                type="result",
                conversation_id=conversation_id,
                assistant_response=summary_result.summary,
                state=ConversationState.COMPLETED,
                resolved_slots=updated_slots,
                pending_clarification=None,
                follow_up_type=follow_up_type,
                effective_question=effective_question,
                intent=intent,
                request_id=req_id,
                sql=sql_response.sql,
                result=formatted,
                chart=visualization,
                summary=summary_result.summary,
                assumptions=summary_result.assumptions,
            )
        except Exception as exc:
            logger.exception(
                "Phase 10 pipeline failed for conversation %s (request_id=%s): %s",
                conversation_id,
                req_id,
                exc,
            )
            db.rollback()
            err_summary = self._summary_generator.generate_error_summary(
                reason=_SAFE_PIPELINE_ERROR_MESSAGE
            )
            self._persist_message(
                db,
                conversation_id=conversation_id,
                role="assistant",
                content=err_summary.summary,
                message_type="system",
                metadata={
                    "request_id": str(req_id),
                    "follow_up_type": follow_up_type,
                    "effective_question": effective_question,
                    "error_type": type(exc).__name__,
                },
            )
            self._state_machine.transition(
                db,
                conversation_id,
                ConversationState.ERROR,
                request_id=req_id,
                release_lock=True,
            )
            db.commit()
            return ConversationMessageResponse(
                type="error",
                conversation_id=conversation_id,
                assistant_response=err_summary.summary,
                state=ConversationState.ERROR,
                resolved_slots=updated_slots,
                pending_clarification=None,
                follow_up_type=follow_up_type,
                effective_question=effective_question,
                intent=intent,
                request_id=req_id,
                error=err_summary.summary,
            )

    def _finish_clarification_resolution(
        self,
        db: Session,
        *,
        conversation_id: uuid.UUID,
        req_id: uuid.UUID,
        user_message: str,
        answers: list[ClarificationAnswer],
        pending_questions: list[ClarificationQuestion],
        schema_name: str,
        run_pipeline: bool = False,
    ) -> ConversationMessageResponse:
        """Shared path for persisting clarification answers, updating slots, and rewriting."""
        self._persist_message(
            db,
            conversation_id=conversation_id,
            role="user",
            content=user_message,
            message_type="clarification_answer",
            metadata={"request_id": str(req_id)},
        )

        # Mark clarification_history rows as answered and map answers to slots
        pending_by_id = {q.id: q for q in pending_questions}
        now = utc_now()
        for ans in answers:
            db.execute(
                update(ClarificationHistory)
                .where(
                    ClarificationHistory.conversation_id == conversation_id,
                    ClarificationHistory.question_id == ans.question_id,
                    ClarificationHistory.status == "pending",
                )
                .values(
                    selected_answer={
                        "selected_option": ans.selected_option,
                        "custom_input": ans.custom_input,
                        "resolved_value": ans.resolved_value,
                    },
                    status="answered",
                    answered_at=now,
                )
            )
            q_obj = pending_by_id.get(ans.question_id)
            slot_name = self._slot_name_for_question(ans.question_id, q_obj)
            self._slot_manager.upsert_slot(
                db,
                conversation_id,
                slot_name=slot_name,
                slot_value=ans.resolved_value,
                confidence=1.0,
                source="clarification_answer",
                is_confirmed=True,
            )

        updated_slots = self._slot_manager.get_slots(db, conversation_id)
        recent_user_msgs = self._load_recent_messages(db, conversation_id, limit=6, role="user")
        original_question = (
            recent_user_msgs[-2]["content"]
            if len(recent_user_msgs) >= 2
            else (recent_user_msgs[-1]["content"] if recent_user_msgs else user_message)
        )

        ctx = self._seed_clarification_store(
            db,
            conversation_id=conversation_id,
            question=original_question,
            schema_name=schema_name,
            slots=updated_slots,
        )

        resolved = self._clarification_service.resolve(
            answers=answers,
            original_question=original_question,
            session_id=str(conversation_id),
            context=ctx,
        )

        # Persist any structured slots returned by QuestionRewriter
        rewriter_slots: dict[str, Any] = {}
        if resolved.resolved_metrics:
            rewriter_slots["metric"] = (
                resolved.resolved_metrics[0]
                if len(resolved.resolved_metrics) == 1
                else resolved.resolved_metrics
            )
        if resolved.filters:
            rewriter_slots["filter"] = resolved.filters
        if resolved.grouping:
            rewriter_slots["grouping"] = (
                resolved.grouping[0] if len(resolved.grouping) == 1 else resolved.grouping
            )
        if resolved.time_range:
            rewriter_slots["time_range"] = resolved.time_range

        if rewriter_slots:
            updated_slots = self._slot_manager.upsert_many(
                db,
                conversation_id,
                rewriter_slots,
                confidence=1.0,
                source="clarification_answer",
                is_confirmed=True,
                merge_filters=False,
            )

        if run_pipeline:
            recent_messages = self._load_recent_messages(db, conversation_id, limit=6)
            return self._execute_analytical_pipeline(
                db,
                conversation_id=conversation_id,
                req_id=req_id,
                effective_question=resolved.rewritten_question,
                schema_name=schema_name,
                updated_slots=updated_slots,
                recent_messages=recent_messages,
                follow_up_type="clarification_answer",
                intent=None,
            )

        assistant_text = (
            f"Got it. Interpreted request: \"{resolved.rewritten_question}\". "
            "Ready for query generation."
        )
        self._persist_message(
            db,
            conversation_id=conversation_id,
            role="assistant",
            content=assistant_text,
            message_type="normal",
            metadata={
                "request_id": str(req_id),
                "follow_up_type": "clarification_answer",
                "effective_question": resolved.rewritten_question,
            },
        )
        self._state_machine.transition(
            db,
            conversation_id,
            ConversationState.READY,
            request_id=req_id,
            clear_pending_clarification=True,
            release_lock=True,
        )
        db.commit()
        return ConversationMessageResponse(
            conversation_id=conversation_id,
            assistant_response=assistant_text,
            state=ConversationState.READY,
            resolved_slots=updated_slots,
            pending_clarification=None,
            follow_up_type="clarification_answer",
            effective_question=resolved.rewritten_question,
            request_id=req_id,
        )

    def _seed_clarification_store(
        self,
        db: Session,
        *,
        conversation_id: uuid.UUID,
        question: str,
        schema_name: str,
        slots: dict[str, SlotData],
    ) -> ClarificationContext:
        """Reconstruct ClarificationContext from DB history & resolved slots."""
        history = (
            db.execute(
                select(ClarificationHistory)
                .where(ClarificationHistory.conversation_id == conversation_id)
                .order_by(ClarificationHistory.created_at)
            )
            .scalars()
            .all()
        )
        answered_questions: dict[str, str] = {}
        asked_questions: list[ClarificationQuestion] = []

        for rec in history:
            asked_questions.append(
                ClarificationQuestion(
                    id=rec.question_id,
                    question=rec.question_text,
                    options=[str(o) for o in (rec.options or [])],
                )
            )
            if rec.status == "answered" and rec.selected_answer is not None:
                if isinstance(rec.selected_answer, dict):
                    val = rec.selected_answer.get("resolved_value") or str(rec.selected_answer)
                else:
                    val = str(rec.selected_answer)
                answered_questions[rec.question_id] = str(val)

        # Also add synthetic answered markers for confirmed slots so DecisionEngine won't re-ask
        for slot_name, slot in slots.items():
            cat = SLOT_TO_AMBIGUITY_CATEGORY.get(slot_name.lower())
            if cat is not None and (slot.is_confirmed or slot.confidence >= 0.8):
                synthetic_id = f"resolved_slot_{slot_name.lower()}"
                if synthetic_id not in answered_questions:
                    answered_questions[synthetic_id] = str(slot.slot_value)
                    asked_questions.append(
                        ClarificationQuestion(
                            id=synthetic_id,
                            question=f"Resolved {slot_name}",
                            category=cat,
                        )
                    )

        ctx = ClarificationContext(
            session_id=str(conversation_id),
            original_question=question,
            schema_name=schema_name,
            asked_questions=asked_questions,
            answered_questions=answered_questions,
        )
        self._clarification_service._session_store.save(ctx)  # noqa: SLF001
        return ctx

    def _load_and_authorize(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        *,
        user_id: uuid.UUID | None,
    ) -> Conversation:
        conv = db.get(Conversation, conversation_id)
        if conv is None:
            raise ConversationNotFoundError(f"Conversation '{conversation_id}' was not found.")
        if conv.user_id is not None:
            if user_id is None or conv.user_id != user_id:
                raise ConversationAccessDeniedError(
                    "You do not have permission to access this conversation."
                )
        return conv

    def _persist_message(
        self,
        db: Session,
        *,
        conversation_id: uuid.UUID,
        role: str,
        content: str,
        message_type: str,
        metadata: dict[str, Any] | None = None,
    ) -> Message:
        msg = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            message_type=message_type,
            metadata_json=sanitize_metadata(metadata),
            created_at=utc_now(),
        )
        db.add(msg)
        db.flush()
        return msg

    def _load_recent_messages(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        *,
        limit: int = 6,
        role: str | None = None,
    ) -> list[dict[str, str]]:
        stmt = select(Message).where(Message.conversation_id == conversation_id)
        if role is not None:
            stmt = stmt.where(Message.role == role)
        stmt = stmt.order_by(Message.created_at.desc()).limit(limit)
        rows = list(reversed(db.execute(stmt).scalars().all()))
        return [{"role": r.role, "content": r.content} for r in rows]

    def _find_duplicate_response(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        request_id: uuid.UUID,
    ) -> ConversationMessageResponse | None:
        msgs = (
            db.execute(
                select(Message)
                .where(
                    Message.conversation_id == conversation_id,
                    Message.role == "assistant",
                )
                .order_by(Message.created_at.desc())
            )
            .scalars()
            .all()
        )
        req_str = str(request_id)
        for msg in msgs:
            meta = msg.metadata_json or {}
            if meta.get("request_id") == req_str:
                state_rec = self._state_machine.get_state_record(db, conversation_id)
                slots = self._slot_manager.get_slots(db, conversation_id)
                return ConversationMessageResponse(
                    conversation_id=conversation_id,
                    assistant_response=msg.content,
                    state=ConversationState(state_rec.current_state),
                    resolved_slots=slots,
                    pending_clarification=self._deserialize_pending(
                        state_rec.pending_clarification
                    ),
                    follow_up_type=meta.get("follow_up_type"),
                    effective_question=meta.get("effective_question"),
                    intent=meta.get("intent"),
                    request_id=request_id,
                )
        return None

    @staticmethod
    def _deserialize_pending(
        raw: dict[str, Any] | None,
    ) -> list[ClarificationQuestion] | None:
        if not raw:
            return None
        questions = raw.get("questions")
        if not questions:
            return None
        return [ClarificationQuestion.model_validate(q) for q in questions]

    @staticmethod
    def _format_clarification_prompt(questions: list[ClarificationQuestion]) -> str:
        lines = ["Please clarify the following before I proceed:"]
        for idx, q in enumerate(questions, start=1):
            opts = f" Options: {', '.join(q.options)}" if q.options else ""
            lines.append(f"{idx}. {q.question}{opts}")
        return "\n".join(lines)

    @staticmethod
    def _slot_name_for_question(
        question_id: str,
        question: ClarificationQuestion | None,
    ) -> str:
        if question and question.category:
            mapping = {
                "missing_metric": "metric",
                "missing_time_period": "time_range",
                "missing_grouping": "grouping",
                "missing_filter": "filter",
                "unclear_ranking": "sorting",
            }
            if question.category in mapping:
                return mapping[question.category]
        cleaned = question_id.lower().replace("clarify_", "").strip()
        return cleaned or "clarification"
