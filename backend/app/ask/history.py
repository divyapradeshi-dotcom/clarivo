from __future__ import annotations

import logging
import uuid

from sqlalchemy.orm import Session

from app.database.models import Conversation, Message, utc_now
from app.schemas.ask_models import AskResponse

logger = logging.getLogger(__name__)

ASK_CONVERSATION_UUID_NAMESPACE = uuid.UUID("6f0f0d4e-8d7a-4f5e-9b2a-1c3d5e7f9a2b")


def ask_conversation_uuid(user_id: uuid.UUID, conversation_id: str) -> uuid.UUID:
    """Return the deterministic app-schema Conversation UUID for a user's Ask chat."""
    return uuid.uuid5(ASK_CONVERSATION_UUID_NAMESPACE, f"{user_id}:{conversation_id}")


class AskHistoryStore:
    """Persists Ask AI question/SQL/answer turns per verified user."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def save_turn(
        self,
        *,
        user_id: uuid.UUID,
        conversation_id: str,
        question: str,
        response: AskResponse,
    ) -> None:
        now = utc_now()
        conversation_uuid = ask_conversation_uuid(user_id, conversation_id)
        conversation = self._db.get(Conversation, conversation_uuid)
        if conversation is None:
            conversation = Conversation(
                id=conversation_uuid,
                user_id=user_id,
                title=question[:255],
                status="COMPLETED",
                created_at=now,
                updated_at=now,
            )
            self._db.add(conversation)
            self._db.flush()
        else:
            if conversation.user_id != user_id:
                raise PermissionError("Conversation does not belong to this user.")
            conversation.updated_at = now
            if not conversation.title:
                conversation.title = question[:255]

        self._db.add(
            Message(
                conversation_id=conversation_uuid,
                role="user",
                content=question,
                message_type="normal",
                metadata_json={"conversation_id": conversation_id},
                created_at=now,
            )
        )

        answer_text = (
            response.answer.strip()
            or response.message.strip()
            or "The assistant did not return an answer."
        )
        metadata: dict[str, object] = {
            "conversation_id": conversation_id,
            "response_type": response.type,
            "sql": response.sql,
            "verified": response.verified,
            "row_count": response.row_count,
            "duration_ms": response.duration_ms,
        }
        if response.chart is not None:
            metadata["chart"] = response.chart.model_dump()
        if response.error:
            metadata["error"] = response.error
        self._db.add(
            Message(
                conversation_id=conversation_uuid,
                role="assistant",
                content=answer_text,
                message_type="clarification" if response.type == "clarification" else "normal",
                metadata_json=metadata,
                created_at=now,
            )
        )
        self._db.commit()
        logger.info(
            "ask.history_saved user_id=%s conversation_id=%s response_type=%s",
            user_id,
            conversation_id,
            response.type,
        )
