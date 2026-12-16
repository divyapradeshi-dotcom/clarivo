from __future__ import annotations

import re
import uuid
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database.models import ResolvedSlot, utc_now
from app.schemas.clarification_models import AmbiguityCategory
from app.schemas.conversation_models import SlotData, SlotSource

# Deterministic regex patterns for fast, reliable slot extraction
_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")
_TOP_LIMIT_RE = re.compile(r"\b(?:top|first|last|limit)\s+(\d{1,5})\b", re.IGNORECASE)
_SORT_DESC_RE = re.compile(
    r"\b(?:sort|order)\s+(?:by\s+\w+\s+)?(?:desc|descending|highest|largest|most)\b|\bdescending\b",
    re.IGNORECASE,
)
_SORT_ASC_RE = re.compile(
    r"\b(?:sort|order)\s+(?:by\s+\w+\s+)?(?:asc|ascending|lowest|smallest|least)\b|\bascending\b",
    re.IGNORECASE,
)
_GROUPING_TIME_RE = re.compile(
    r"\b(month|day|week|quarter|year)[-\s]?wise\b|\bby\s+(month|day|week|quarter|year|category|state|city|status|seller|product|customer)\b",
    re.IGNORECASE,
)
_ONLY_FILTER_RE = re.compile(
    r"\b(?:only\s+(?:show|include|for)|filter\s+(?:by|for)|where)\s+([A-Za-z0-9_\s='-]+?)(?:\s+(?:and|in|for|sorted|ordered|top|limit)\b|[.,?!]|$)",
    re.IGNORECASE,
)
_CLEAR_FILTER_RE = re.compile(
    r"\b(?:clear|remove|drop|reset)\s+(?:the\s+)?(filter|filters|year|sorting|sort|limit|grouping)\b",
    re.IGNORECASE,
)

# Maps slot names to Phase 6 AmbiguityCategory so DecisionEngine skips already-resolved slots
SLOT_TO_AMBIGUITY_CATEGORY: dict[str, AmbiguityCategory] = {
    "metric": "missing_metric",
    "year": "missing_time_period",
    "time_range": "missing_time_period",
    "grouping": "missing_grouping",
    "filter": "missing_filter",
    "filters": "missing_filter",
    "sorting": "unclear_ranking",
    "limit": "unclear_ranking",
}


class SlotManager:
    """Manages persistent, per-conversation resolved slots with deterministic merging."""

    def get_slots(self, db: Session, conversation_id: uuid.UUID) -> dict[str, SlotData]:
        """Load all active resolved slots for a conversation."""
        stmt = (
            select(ResolvedSlot)
            .where(ResolvedSlot.conversation_id == conversation_id)
            .order_by(ResolvedSlot.slot_name)
        )
        rows = db.execute(stmt).scalars().all()
        return {
            row.slot_name: SlotData(
                slot_name=row.slot_name,
                slot_value=row.slot_value,
                confidence=row.confidence,
                source=row.source,  # type: ignore[arg-type]
                is_confirmed=row.is_confirmed,
                updated_at=row.updated_at,
            )
            for row in rows
        }

    def upsert_slot(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        *,
        slot_name: str,
        slot_value: Any,
        confidence: float = 1.0,
        source: SlotSource = "user_input",
        is_confirmed: bool = True,
        merge_filters: bool = True,
    ) -> SlotData:
        """
        Insert or update a single slot for a conversation.

        Enforces one active row per (conversation_id, slot_name).
        When `slot_name == 'filter'` (or `'filters'`) and `merge_filters=True`,
        new filter entries are merged with existing filters unless explicitly replaced.
        """
        normalized_name = slot_name.strip().lower()
        existing = db.execute(
            select(ResolvedSlot).where(
                ResolvedSlot.conversation_id == conversation_id,
                ResolvedSlot.slot_name == normalized_name,
            )
        ).scalar_one_or_none()

        effective_value = slot_value
        if (
            merge_filters
            and normalized_name in ("filter", "filters")
            and existing is not None
        ):
            effective_value = self._merge_filter_values(existing.slot_value, slot_value)

        now = utc_now()
        if existing is None:
            record = ResolvedSlot(
                conversation_id=conversation_id,
                slot_name=normalized_name,
                slot_value=effective_value,
                confidence=float(confidence),
                source=source,
                is_confirmed=is_confirmed,
                updated_at=now,
            )
            db.add(record)
            db.flush()
            return SlotData(
                slot_name=record.slot_name,
                slot_value=record.slot_value,
                confidence=record.confidence,
                source=record.source,  # type: ignore[arg-type]
                is_confirmed=record.is_confirmed,
                updated_at=record.updated_at,
            )

        existing.slot_value = effective_value
        existing.confidence = float(confidence)
        existing.source = source
        existing.is_confirmed = is_confirmed
        existing.updated_at = now
        db.flush()
        return SlotData(
            slot_name=existing.slot_name,
            slot_value=existing.slot_value,
            confidence=existing.confidence,
            source=existing.source,  # type: ignore[arg-type]
            is_confirmed=existing.is_confirmed,
            updated_at=existing.updated_at,
        )

    def upsert_many(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        slots: dict[str, Any],
        *,
        confidence: float = 1.0,
        source: SlotSource = "user_input",
        is_confirmed: bool = True,
        merge_filters: bool = True,
    ) -> dict[str, SlotData]:
        """Upsert multiple slots atomically within the current transaction."""
        for name, value in slots.items():
            if value is None or (isinstance(value, str) and not value.strip()):
                continue
            if isinstance(value, (list, dict)) and not value:
                continue
            self.upsert_slot(
                db,
                conversation_id,
                slot_name=name,
                slot_value=value,
                confidence=confidence,
                source=source,
                is_confirmed=is_confirmed,
                merge_filters=merge_filters,
            )
        return self.get_slots(db, conversation_id)

    def clear_slots(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        slot_names: list[str],
    ) -> dict[str, SlotData]:
        """Remove specific slots from a conversation."""
        normalized = [s.strip().lower() for s in slot_names if s.strip()]
        if normalized:
            db.execute(
                delete(ResolvedSlot).where(
                    ResolvedSlot.conversation_id == conversation_id,
                    ResolvedSlot.slot_name.in_(normalized),
                )
            )
            db.flush()
        return self.get_slots(db, conversation_id)

    def clear_all_slots(self, db: Session, conversation_id: uuid.UUID) -> None:
        """Clear all resolved slots for a conversation (e.g., on new unrelated request or reset)."""
        db.execute(
            delete(ResolvedSlot).where(ResolvedSlot.conversation_id == conversation_id)
        )
        db.flush()

    @staticmethod
    def extract_deterministic_slots(text: str) -> tuple[dict[str, Any], list[str]]:
        """
        Extract explicit slots and cleared slot names deterministically from user text.

        Returns (extracted_slots, cleared_slot_names).
        Never invents missing values.
        """
        extracted: dict[str, Any] = {}
        cleared: list[str] = []

        if not text or not text.strip():
            return extracted, cleared

        # Check explicit clear/remove commands first
        for match in _CLEAR_FILTER_RE.finditer(text):
            target = match.group(1).lower()
            if target in ("filters", "filter"):
                cleared.append("filter")
            elif target in ("sort", "sorting"):
                cleared.append("sorting")
            else:
                cleared.append(target)

        # Year
        year_match = _YEAR_RE.search(text)
        if year_match:
            extracted["year"] = int(year_match.group(1))

        # Limit / Top N
        limit_match = _TOP_LIMIT_RE.search(text)
        if limit_match:
            extracted["limit"] = int(limit_match.group(1))

        # Sorting direction
        if _SORT_DESC_RE.search(text):
            extracted["sorting"] = "desc"
        elif _SORT_ASC_RE.search(text):
            extracted["sorting"] = "asc"

        # Grouping
        grp_match = _GROUPING_TIME_RE.search(text)
        if grp_match:
            grouping_val = (grp_match.group(1) or grp_match.group(2)).lower()
            extracted["grouping"] = grouping_val

        # Explicit "only show X" / "filter by X"
        filter_match = _ONLY_FILTER_RE.search(text)
        if filter_match:
            raw_filter = filter_match.group(1).strip()
            if raw_filter:
                extracted["filter"] = [raw_filter]

        return extracted, list(dict.fromkeys(cleared))

    @staticmethod
    def resolved_ambiguity_categories(slots: dict[str, SlotData]) -> set[AmbiguityCategory]:
        """Return AmbiguityCategory values already satisfied by confirmed/resolved slots."""
        categories: set[AmbiguityCategory] = set()
        for name, slot in slots.items():
            if slot.is_confirmed or slot.confidence >= 0.8:
                cat = SLOT_TO_AMBIGUITY_CATEGORY.get(name.lower())
                if cat is not None:
                    categories.add(cat)
        return categories

    @staticmethod
    def format_slots_for_context(slots: dict[str, SlotData]) -> str:
        """Render resolved slots compactly for LLM prompts without bloating context."""
        if not slots:
            return "None"
        lines: list[str] = []
        for name, slot in sorted(slots.items()):
            conf_tag = "confirmed" if slot.is_confirmed else f"inferred:{slot.confidence:.2f}"
            lines.append(f"- {name}: {slot.slot_value!r} ({conf_tag}, source={slot.source})")
        return "\n".join(lines)

    @staticmethod
    def _merge_filter_values(existing: Any, incoming: Any) -> list[Any]:
        """Merge filter values into a deduplicated list while preserving existing constraints."""
        base_list = existing if isinstance(existing, list) else [existing]
        new_list = incoming if isinstance(incoming, list) else [incoming]
        merged: list[Any] = []
        seen: set[str] = set()
        for item in [*base_list, *new_list]:
            key = str(item).strip().lower()
            if key and key not in seen:
                seen.add(key)
                merged.append(item)
        return merged
