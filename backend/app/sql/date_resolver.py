from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.clarification.semantic_layer import SchemaInventory, SemanticLayer
from app.config import get_settings
from app.schemas.clarification_models import SemanticMapping
from app.schemas.conversation_models import SlotData
from app.schemas.schema_models import DatabaseSchema
from app.schemas.sql_models import ResolvedDateRange

_DATE_RANGE_RE = re.compile(
    r"(?:from|between)?\s*(\d{4}-\d{2}-\d{2})\s*(?:to|and|-|through)\s*(\d{4}-\d{2}-\d{2})",
    re.IGNORECASE,
)
_SINGLE_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
_LAST_N_DAYS_RE = re.compile(r"\b(?:last|past)\s+(\d{1,4})\s+days?\b", re.IGNORECASE)
_YEAR_RE = re.compile(r"\b(?:in|for|year)?\s*(19\d{2}|20\d{2})\b", re.IGNORECASE)

_NAMED_EXPRESSIONS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\btoday\b", re.IGNORECASE), "today"),
    (re.compile(r"\byesterday\b", re.IGNORECASE), "yesterday"),
    (re.compile(r"\btomorrow\b", re.IGNORECASE), "tomorrow"),
    (re.compile(r"\bthis\s+week\b", re.IGNORECASE), "this_week"),
    (re.compile(r"\blast\s+week\b", re.IGNORECASE), "last_week"),
    (re.compile(r"\bthis\s+month\b", re.IGNORECASE), "this_month"),
    (re.compile(r"\blast\s+month\b", re.IGNORECASE), "last_month"),
    (re.compile(r"\bthis\s+quarter\b", re.IGNORECASE), "this_quarter"),
    (re.compile(r"\blast\s+quarter\b", re.IGNORECASE), "last_quarter"),
    (re.compile(r"\bthis\s+year\b", re.IGNORECASE), "this_year"),
    (re.compile(r"\blast\s+year\b", re.IGNORECASE), "last_year"),
]

_SALES_PURCHASE_INTENT_RE = re.compile(
    r"\b(sales|sale|revenue|purchase|purchases|purchased|order|orders|spend|spending|bought|gmv)\b",
    re.IGNORECASE,
)

_PURCHASE_DATE_PRIORITY: tuple[str, ...] = (
    "order_purchase_timestamp",
    "purchase_date",
    "purchased_at",
    "order_date",
    "sales_date",
    "sale_date",
    "transaction_date",
)


class InvalidDateExpressionError(ValueError):
    """Raised when an explicit date or date range is invalid (e.g., Feb 30 or start > end)."""


def _add_months(anchor: date, months: int) -> date:
    """Return the first day of the month shifted by `months` from `anchor`."""
    month_index = anchor.year * 12 + (anchor.month - 1) + months
    year, month_zero = divmod(month_index, 12)
    return date(year, month_zero + 1, 1)


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_]+", text.lower()))


class DateResolver:
    """Deterministic timezone-aware date expression resolver for SQL generation."""

    def __init__(self, timezone: str | None = None) -> None:
        configured_tz = timezone or get_settings().APP_TIMEZONE or "Asia/Kolkata"
        try:
            self._zone = ZoneInfo(configured_tz)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Unknown timezone '{configured_tz}'.") from exc
        self._timezone = configured_tz
        self._semantic_layer = SemanticLayer()

    @property
    def timezone(self) -> str:
        return self._timezone

    def current_date(self, now: date | datetime | None = None) -> date:
        """Return the current date in the configured application timezone."""
        if now is None:
            return datetime.now(self._zone).date()
        if isinstance(now, datetime):
            if now.tzinfo is None:
                return now.replace(tzinfo=self._zone).date()
            return now.astimezone(self._zone).date()
        return now

    def resolve(
        self,
        *,
        question: str,
        schema: DatabaseSchema | None = None,
        resolved_slots: dict[str, SlotData | Any] | None = None,
        semantic_mappings: list[SemanticMapping] | None = None,
        now: date | datetime | None = None,
    ) -> ResolvedDateRange | None:
        """
        Resolve any date expression in `question` or `resolved_slots` into a half-open
        `[start_date, end_date_exclusive)` range and select the schema-grounded date column.

        Returns `None` when neither the question nor resolved slots specify a date restriction.
        """
        today = self.current_date(now)
        slot_values = self._normalize_slots(resolved_slots)

        expression_text = self._extract_expression_source(question, slot_values)
        if expression_text is None:
            return None

        expr_name, start_d, end_d_excl = self._resolve_dates(expression_text, today)

        date_column: str | None = None
        requires_clarification = False
        clarification_reason: str | None = None
        candidate_columns: list[str] = []

        if schema is not None:
            inventory = self._semantic_layer.build_inventory(schema)
            date_column, requires_clarification, clarification_reason, candidate_columns = (
                self._select_date_column(
                    question=question,
                    inventory=inventory,
                    slot_values=slot_values,
                    semantic_mappings=semantic_mappings or [],
                )
            )

        return ResolvedDateRange(
            expression=expr_name,
            start_date=start_d.isoformat(),
            end_date_exclusive=end_d_excl.isoformat(),
            timezone=self._timezone,
            date_column=date_column,
            requires_clarification=requires_clarification,
            clarification_reason=clarification_reason,
            candidate_columns=candidate_columns,
        )

    @staticmethod
    def _normalize_slots(resolved_slots: dict[str, SlotData | Any] | None) -> dict[str, Any]:
        if not resolved_slots:
            return {}
        normalized: dict[str, Any] = {}
        for key, value in resolved_slots.items():
            if isinstance(value, SlotData):
                normalized[key.lower()] = value.slot_value
            else:
                normalized[key.lower()] = value
        return normalized

    @staticmethod
    def _extract_expression_source(question: str, slot_values: dict[str, Any]) -> str | None:
        if DateResolver._has_date_expression(question):
            return question

        for slot_key in ("date_range", "time_range", "year"):
            val = slot_values.get(slot_key)
            if val is not None and str(val).strip():
                candidate = str(val).strip()
                if DateResolver._has_date_expression(candidate):
                    return candidate
        return None

    @staticmethod
    def _has_date_expression(text: str) -> bool:
        if _DATE_RANGE_RE.search(text):
            return True
        if _SINGLE_DATE_RE.search(text):
            return True
        if _LAST_N_DAYS_RE.search(text):
            return True
        if any(pattern.search(text) for pattern, _ in _NAMED_EXPRESSIONS):
            return True
        if _YEAR_RE.search(text):
            return True
        return False

    def _resolve_dates(self, text: str, today: date) -> tuple[str, date, date]:
        range_match = _DATE_RANGE_RE.search(text)
        if range_match:
            try:
                start_d = date.fromisoformat(range_match.group(1))
                end_d = date.fromisoformat(range_match.group(2))
            except ValueError as exc:
                raise InvalidDateExpressionError(f"Invalid explicit date range: {exc}") from exc
            if end_d < start_d:
                raise InvalidDateExpressionError(
                    f"Date range end ({end_d.isoformat()}) cannot be earlier than start ({start_d.isoformat()})."
                )
            return (
                f"{start_d.isoformat()}_to_{end_d.isoformat()}",
                start_d,
                end_d + timedelta(days=1),
            )

        single_match = _SINGLE_DATE_RE.search(text)
        if single_match:
            try:
                target_d = date.fromisoformat(single_match.group(1))
            except ValueError as exc:
                raise InvalidDateExpressionError(f"Invalid explicit date: {exc}") from exc
            return target_d.isoformat(), target_d, target_d + timedelta(days=1)

        last_n_match = _LAST_N_DAYS_RE.search(text)
        if last_n_match:
            days = int(last_n_match.group(1))
            if days <= 0:
                raise InvalidDateExpressionError("Number of days must be positive.")
            start_d = today - timedelta(days=days - 1)
            end_d_excl = today + timedelta(days=1)
            return f"last_{days}_days", start_d, end_d_excl

        for pattern, name in _NAMED_EXPRESSIONS:
            if pattern.search(text):
                return (name, *self._resolve_named_expression(name, today))

        year_match = _YEAR_RE.search(text)
        if year_match:
            year = int(year_match.group(1))
            return f"year_{year}", date(year, 1, 1), date(year + 1, 1, 1)

        raise InvalidDateExpressionError(f"Could not parse date expression from '{text}'.")

    @staticmethod
    def _resolve_named_expression(name: str, today: date) -> tuple[date, date]:
        if name == "today":
            return today, today + timedelta(days=1)
        if name == "yesterday":
            return today - timedelta(days=1), today
        if name == "tomorrow":
            return today + timedelta(days=1), today + timedelta(days=2)
        if name == "this_week":
            start = today - timedelta(days=today.weekday())
            return start, start + timedelta(days=7)
        if name == "last_week":
            this_week_start = today - timedelta(days=today.weekday())
            start = this_week_start - timedelta(days=7)
            return start, this_week_start
        if name == "this_month":
            start = today.replace(day=1)
            return start, _add_months(start, 1)
        if name == "last_month":
            this_month_start = today.replace(day=1)
            start = _add_months(this_month_start, -1)
            return start, this_month_start
        if name == "this_quarter":
            q_start_month = ((today.month - 1) // 3) * 3 + 1
            start = date(today.year, q_start_month, 1)
            return start, _add_months(start, 3)
        if name == "last_quarter":
            q_start_month = ((today.month - 1) // 3) * 3 + 1
            this_q_start = date(today.year, q_start_month, 1)
            start = _add_months(this_q_start, -3)
            return start, this_q_start
        if name == "this_year":
            return date(today.year, 1, 1), date(today.year + 1, 1, 1)
        if name == "last_year":
            return date(today.year - 1, 1, 1), date(today.year, 1, 1)
        raise InvalidDateExpressionError(f"Unsupported named date expression '{name}'.")

    @staticmethod
    def _select_date_column(
        *,
        question: str,
        inventory: SchemaInventory,
        slot_values: dict[str, Any],
        semantic_mappings: list[SemanticMapping],
    ) -> tuple[str | None, bool, str | None, list[str]]:
        available_dates = list(inventory.date_columns)
        if not available_dates:
            return (
                None,
                True,
                "No date or timestamp columns exist in the schema to apply the requested date filter.",
                [],
            )

        # 1. Explicit date-column slot supplied by the user.
        for key in ("date_column", "time_column"):
            slot_col = slot_values.get(key)
            if isinstance(slot_col, str) and slot_col.strip():
                candidate = slot_col.strip()
                if candidate in available_dates:
                    return candidate, False, None, [candidate]
                bare_matches = [
                    col for col in available_dates if col.endswith(f".{candidate}")
                ]
                if len(bare_matches) == 1:
                    return bare_matches[0], False, None, bare_matches

        q_lower = question.lower()
        q_tokens = _tokenize(question)
        mentioned_tables = [
            tname for tname in inventory.tables_by_name if tname.lower() in q_tokens
        ]

        # 2. Explicit date column mentioned in the natural-language question
        #    (e.g., purchase_date, order_date, sales_date, transaction_date, created_at,
        #    their space-separated forms like "order date", or qualified table.column).
        explicit_col_matches: list[str] = []
        for fq_col in available_dates:
            col_name = fq_col.split(".", 1)[1].lower()
            phrase = col_name.replace("_", " ")
            fq_pattern = rf"(?<![a-z0-9_]){re.escape(fq_col.lower())}(?![a-z0-9_])"
            col_pattern = rf"\b{re.escape(col_name)}\b"
            phrase_pattern = rf"\b{re.escape(phrase)}\b"
            if (
                re.search(fq_pattern, q_lower)
                or re.search(col_pattern, q_lower)
                or (phrase != col_name and re.search(phrase_pattern, q_lower))
            ):
                explicit_col_matches.append(fq_col)

        if len(explicit_col_matches) == 1:
            return explicit_col_matches[0], False, None, explicit_col_matches
        if len(explicit_col_matches) > 1:
            if mentioned_tables:
                scoped_explicit = [
                    col
                    for col in explicit_col_matches
                    if col.split(".", 1)[0] in mentioned_tables
                ]
                if len(scoped_explicit) == 1:
                    return scoped_explicit[0], False, None, scoped_explicit
                if scoped_explicit:
                    explicit_col_matches = scoped_explicit
            return (
                None,
                True,
                f"Multiple date columns could apply ({', '.join(explicit_col_matches)}). Please clarify which date to filter by.",
                explicit_col_matches,
            )

        # 3. Explicit date intent in the user's question for known e-commerce workflows.
        explicit_preferences = [
            (
                r"\b(review|reviews|reviewed|review creation)\b",
                ["order_reviews.review_creation_date"],
            ),
            (
                r"\b(review answer|review response)\b",
                ["order_reviews.review_answer_timestamp"],
            ),
            (
                r"\b(approved|approval)\b",
                ["orders.order_approved_at"],
            ),
            (
                r"\b(delivered to customer|customer delivery)\b",
                ["orders.order_delivered_customer_date"],
            ),
            (
                r"\b(delivered to carrier|carrier delivery)\b",
                ["orders.order_delivered_carrier_date"],
            ),
            (
                r"\b(estimated delivery|expected delivery)\b",
                ["orders.order_estimated_delivery_date"],
            ),
            (
                r"\b(shipping limit|shipping deadline)\b",
                ["order_items.shipping_limit_date"],
            ),
            (
                r"\b(purchased|purchase|placed|order placement)\b",
                ["orders.order_purchase_timestamp"],
            ),
        ]
        for pattern, preferred_columns in explicit_preferences:
            if re.search(pattern, q_lower):
                matches = [col for col in preferred_columns if col in available_dates]
                if len(matches) == 1:
                    return matches[0], False, None, matches

        # 4. Use semantic mappings when exactly one date column is mapped.
        mapped_dates: list[str] = []
        for mapping in semantic_mappings:
            for col in mapping.mapped_columns:
                if col in available_dates and col not in mapped_dates:
                    mapped_dates.append(col)
        if len(mapped_dates) == 1:
            return mapped_dates[0], False, None, mapped_dates

        # 5. Purchase-date default for date-related sales or purchase questions,
        #    only when the schema actually contains an appropriate purchase/order date column.
        if _SALES_PURCHASE_INTENT_RE.search(q_lower):
            scoped_for_purchase = (
                [
                    col
                    for col in available_dates
                    if col.split(".", 1)[0] in mentioned_tables
                ]
                if mentioned_tables
                else available_dates
            )
            if not scoped_for_purchase:
                scoped_for_purchase = available_dates

            for preferred_col_name in _PURCHASE_DATE_PRIORITY:
                matches = [
                    col
                    for col in scoped_for_purchase
                    if col.split(".", 1)[1].lower() == preferred_col_name
                ]
                if len(matches) == 1:
                    return matches[0], False, None, matches
                if len(matches) > 1:
                    return (
                        None,
                        True,
                        f"Multiple purchase date columns could apply ({', '.join(matches)}). Please clarify which date to filter by.",
                        matches,
                    )

        # 6. If only one date column exists, use it.
        if len(available_dates) == 1:
            return available_dates[0], False, None, available_dates

        # 7. Table-name and column-name token matching.
        scoped_dates = (
            [
                col
                for col in available_dates
                if col.split(".", 1)[0] in mentioned_tables
            ]
            if mentioned_tables
            else available_dates
        )
        if not scoped_dates:
            scoped_dates = available_dates
        if len(scoped_dates) == 1:
            return scoped_dates[0], False, None, scoped_dates

        scored: list[tuple[int, str]] = []
        for fq_col in scoped_dates:
            col_name = fq_col.split(".", 1)[1]
            col_tokens = set(col_name.lower().split("_")) - {
                "at",
                "date",
                "time",
                "timestamp",
                "on",
            }
            overlap = len(q_tokens & col_tokens)
            if overlap > 0:
                scored.append((overlap, fq_col))

        if scored:
            max_score = max(score for score, _ in scored)
            top_cols = [col for score, col in scored if score == max_score]
            if len(top_cols) == 1:
                return top_cols[0], False, None, top_cols
            return (
                None,
                True,
                f"Multiple date columns could apply ({', '.join(top_cols)}). Please clarify which date to filter by.",
                top_cols,
            )

        return (
            None,
            True,
            f"Multiple date columns exist in the schema ({', '.join(scoped_dates)}). Please clarify which date column to use.",
            scoped_dates,
        )
