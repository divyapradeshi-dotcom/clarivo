from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database.models import Conversation, ConversationStateRecord, utc_now
from app.schemas.conversation_models import ConversationState

VALID_TRANSITIONS: dict[ConversationState, frozenset[ConversationState]] = {
    ConversationState.NEW: frozenset({ConversationState.ANALYZING}),
    ConversationState.ANALYZING: frozenset(
        {
            ConversationState.NEEDS_CLARIFICATION,
            ConversationState.READY,
            ConversationState.ERROR,
        }
    ),
    ConversationState.NEEDS_CLARIFICATION: frozenset(
        {
            ConversationState.ANALYZING,
            ConversationState.ERROR,
        }
    ),
    ConversationState.READY: frozenset(
        {
            ConversationState.PROCESSING,
            ConversationState.ANALYZING,
            ConversationState.ERROR,
        }
    ),
    ConversationState.PROCESSING: frozenset(
        {
            ConversationState.COMPLETED,
            ConversationState.ERROR,
        }
    ),
    ConversationState.COMPLETED: frozenset({ConversationState.ANALYZING}),
    ConversationState.ERROR: frozenset({ConversationState.ANALYZING}),
}


class InvalidStateTransitionError(ValueError):
    """Raised when attempting an invalid conversation state transition."""


class ConcurrentRequestError(RuntimeError):
    """Raised when another request is already mutating the conversation."""


class ConversationNotFoundError(KeyError):
    """Raised when the referenced conversation_id does not exist."""


class ConversationStateMachine:
    """Deterministic, DB-backed state machine for Clarivo conversations."""

    @staticmethod
    def can_transition(
        current: ConversationState | str,
        target: ConversationState | str,
    ) -> bool:
        """Return True if transitioning from `current` to `target` is valid."""
        curr = ConversationState(current)
        tgt = ConversationState(target)
        return tgt in VALID_TRANSITIONS.get(curr, frozenset())

    @staticmethod
    def validate_transition(
        current: ConversationState | str,
        target: ConversationState | str,
    ) -> ConversationState:
        """Validate transition from `current` to `target` or raise InvalidStateTransitionError."""
        curr = ConversationState(current)
        tgt = ConversationState(target)
        if not ConversationStateMachine.can_transition(curr, tgt):
            raise InvalidStateTransitionError(
                f"Invalid state transition from '{curr.value}' to '{tgt.value}'."
            )
        return tgt

    def get_state_record(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> ConversationStateRecord:
        """Load the persisted ConversationStateRecord for a conversation."""
        stmt = select(ConversationStateRecord).where(
            ConversationStateRecord.conversation_id == conversation_id
        )
        if for_update and db.bind is not None and db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update()
        record = db.execute(stmt).scalar_one_or_none()
        if record is None:
            raise ConversationNotFoundError(f"Conversation '{conversation_id}' was not found.")
        return record

    def acquire_request(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        *,
        request_id: uuid.UUID,
        target_state: ConversationState = ConversationState.ANALYZING,
    ) -> ConversationStateRecord:
        """
        Atomically acquire the active_request_id lock and transition to `target_state`.

        Uses optimistic version checking (and row locking on PostgreSQL) to prevent
        simultaneous requests from corrupting conversation state.
        """
        record = self.get_state_record(db, conversation_id, for_update=True)

        if record.active_request_id is not None:
            if record.active_request_id == request_id:
                return record
            raise ConcurrentRequestError(
                f"Conversation '{conversation_id}' is already processing request '{record.active_request_id}'."
            )

        self.validate_transition(record.current_state, target_state)

        now = utc_now()
        result = db.execute(
            update(ConversationStateRecord)
            .where(
                ConversationStateRecord.id == record.id,
                ConversationStateRecord.version == record.version,
                ConversationStateRecord.active_request_id.is_(None),
            )
            .values(
                current_state=target_state.value,
                active_request_id=request_id,
                version=record.version + 1,
                updated_at=now,
            )
        )
        if result.rowcount != 1:
            raise ConcurrentRequestError(
                f"Concurrent modification detected for conversation '{conversation_id}'."
            )

        db.execute(
            update(Conversation)
            .where(Conversation.id == conversation_id)
            .values(status=target_state.value, updated_at=now)
        )
        db.flush()
        db.refresh(record)
        return record

    def transition(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        target_state: ConversationState,
        *,
        request_id: uuid.UUID | None = None,
        pending_clarification: dict[str, Any] | None = None,
        clear_pending_clarification: bool = False,
        release_lock: bool = False,
    ) -> ConversationStateRecord:
        """Validate and persist a state transition in PostgreSQL."""
        record = self.get_state_record(db, conversation_id, for_update=True)
        if request_id is not None and record.active_request_id not in (None, request_id):
            raise ConcurrentRequestError(
                f"Request '{request_id}' does not hold the active lock for conversation '{conversation_id}'."
            )

        self.validate_transition(record.current_state, target_state)

        now = utc_now()
        next_pending = record.pending_clarification
        if clear_pending_clarification:
            next_pending = None
        elif pending_clarification is not None:
            next_pending = pending_clarification

        next_active_req = None if release_lock else record.active_request_id

        result = db.execute(
            update(ConversationStateRecord)
            .where(
                ConversationStateRecord.id == record.id,
                ConversationStateRecord.version == record.version,
            )
            .values(
                current_state=target_state.value,
                pending_clarification=next_pending,
                active_request_id=next_active_req,
                version=record.version + 1,
                updated_at=now,
            )
        )
        if result.rowcount != 1:
            raise ConcurrentRequestError(
                f"Concurrent state update detected for conversation '{conversation_id}'."
            )

        db.execute(
            update(Conversation)
            .where(Conversation.id == conversation_id)
            .values(status=target_state.value, updated_at=now)
        )
        db.flush()
        db.refresh(record)
        return record

    def release_lock(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        *,
        request_id: uuid.UUID | None = None,
    ) -> None:
        """Release active_request_id lock without changing current_state."""
        record = self.get_state_record(db, conversation_id, for_update=True)
        if request_id is not None and record.active_request_id not in (None, request_id):
            return
        if record.active_request_id is None:
            return
        db.execute(
            update(ConversationStateRecord)
            .where(ConversationStateRecord.id == record.id)
            .values(
                active_request_id=None,
                version=record.version + 1,
                updated_at=utc_now(),
            )
        )
        db.flush()
