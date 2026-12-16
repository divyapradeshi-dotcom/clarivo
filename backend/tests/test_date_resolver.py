from datetime import date, datetime, timezone

import pytest

from app.schemas.clarification_models import SemanticMapping
from app.schemas.conversation_models import SlotData
from app.schemas.schema_models import ColumnInfo, DatabaseSchema, TableInfo
from app.sql.date_resolver import DateResolver, InvalidDateExpressionError


def _schema_with_dates(*date_cols: tuple[str, str]) -> DatabaseSchema:
    tables_map: dict[str, list[ColumnInfo]] = {}
    for table_name, col_name in date_cols:
        tables_map.setdefault(table_name, []).append(
            ColumnInfo(name=col_name, data_type="timestamp with time zone", is_nullable=False)
        )
    return DatabaseSchema(
        database="clarivo",
        schema_name="public",
        extracted_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        tables=[
            TableInfo(schema_name="public", table_name=t, columns=cols)
            for t, cols in tables_map.items()
        ],
    )


def test_today_yesterday_tomorrow():
    resolver = DateResolver(timezone="Asia/Kolkata")
    anchor = date(2026, 5, 15)

    res_today = resolver.resolve(question="Show events today", now=anchor)
    assert res_today is not None
    assert res_today.expression == "today"
    assert res_today.start_date == "2026-05-15"
    assert res_today.end_date_exclusive == "2026-05-16"
    assert res_today.timezone == "Asia/Kolkata"

    res_yesterday = resolver.resolve(question="Show events yesterday", now=anchor)
    assert res_yesterday is not None
    assert res_yesterday.start_date == "2026-05-14"
    assert res_yesterday.end_date_exclusive == "2026-05-15"

    res_tomorrow = resolver.resolve(question="Show events tomorrow", now=anchor)
    assert res_tomorrow is not None
    assert res_tomorrow.start_date == "2026-05-16"
    assert res_tomorrow.end_date_exclusive == "2026-05-17"


def test_this_week_and_last_week_iso_monday_sunday():
    resolver = DateResolver(timezone="Asia/Kolkata")
    # 2026-05-13 is a Wednesday (weekday=2); Monday is 2026-05-11
    anchor = date(2026, 5, 13)

    this_week = resolver.resolve(question="Activity this week", now=anchor)
    assert this_week is not None
    assert this_week.start_date == "2026-05-11"
    assert this_week.end_date_exclusive == "2026-05-18"

    last_week = resolver.resolve(question="Activity last week", now=anchor)
    assert last_week is not None
    assert last_week.start_date == "2026-05-04"
    assert last_week.end_date_exclusive == "2026-05-11"


def test_this_month_and_last_month():
    resolver = DateResolver(timezone="Asia/Kolkata")
    anchor = date(2026, 12, 16)

    this_month = resolver.resolve(question="Revenue this month", now=anchor)
    assert this_month is not None
    assert this_month.start_date == "2026-12-01"
    assert this_month.end_date_exclusive == "2027-01-01"

    last_month = resolver.resolve(question="Revenue last month", now=anchor)
    assert last_month is not None
    assert last_month.expression == "last_month"
    assert last_month.start_date == "2026-11-01"
    assert last_month.end_date_exclusive == "2026-12-01"


def test_this_year_and_last_year():
    resolver = DateResolver(timezone="Asia/Kolkata")
    anchor = date(2026, 6, 10)

    this_year = resolver.resolve(question="Totals this year", now=anchor)
    assert this_year is not None
    assert this_year.start_date == "2026-01-01"
    assert this_year.end_date_exclusive == "2027-01-01"

    last_year = resolver.resolve(question="Totals last year", now=anchor)
    assert last_year is not None
    assert last_year.start_date == "2025-01-01"
    assert last_year.end_date_exclusive == "2026-01-01"


def test_this_quarter_and_last_quarter():
    resolver = DateResolver(timezone="Asia/Kolkata")
    anchor = date(2026, 1, 15)  # Q1

    this_q = resolver.resolve(question="Metrics this quarter", now=anchor)
    assert this_q is not None
    assert this_q.start_date == "2026-01-01"
    assert this_q.end_date_exclusive == "2026-04-01"

    last_q = resolver.resolve(question="Metrics last quarter", now=anchor)
    assert last_q is not None
    assert last_q.start_date == "2025-10-01"
    assert last_q.end_date_exclusive == "2026-01-01"


def test_last_n_days():
    resolver = DateResolver(timezone="Asia/Kolkata")
    anchor = date(2026, 5, 10)

    last_7 = resolver.resolve(question="Users in the last 7 days", now=anchor)
    assert last_7 is not None
    assert last_7.expression == "last_7_days"
    assert last_7.start_date == "2026-05-04"
    assert last_7.end_date_exclusive == "2026-05-11"

    last_30 = resolver.resolve(question="Users in the last 30 days", now=anchor)
    assert last_30 is not None
    assert last_30.start_date == "2026-04-11"
    assert last_30.end_date_exclusive == "2026-05-11"


def test_explicit_date_ranges_and_specific_year():
    resolver = DateResolver(timezone="Asia/Kolkata")

    explicit = resolver.resolve(
        question="Show shipments from 2025-02-01 to 2025-02-28",
        now=date(2026, 1, 1),
    )
    assert explicit is not None
    assert explicit.start_date == "2025-02-01"
    assert explicit.end_date_exclusive == "2025-03-01"

    year_2025 = resolver.resolve(question="Total revenue in 2025", now=date(2026, 1, 1))
    assert year_2025 is not None
    assert year_2025.start_date == "2025-01-01"
    assert year_2025.end_date_exclusive == "2026-01-01"

    with pytest.raises(InvalidDateExpressionError):
        resolver.resolve(question="From 2025-05-10 to 2025-05-01")


def test_leap_year_and_month_year_boundaries():
    resolver = DateResolver(timezone="Asia/Kolkata")

    # Leap year Feb 2024
    leap_last_month = resolver.resolve(question="Sales last month", now=date(2024, 3, 1))
    assert leap_last_month is not None
    assert leap_last_month.start_date == "2024-02-01"
    assert leap_last_month.end_date_exclusive == "2024-03-01"

    # Non-leap year Feb 2025
    non_leap = resolver.resolve(question="Sales last month", now=date(2025, 3, 1))
    assert non_leap is not None
    assert non_leap.start_date == "2025-02-01"
    assert non_leap.end_date_exclusive == "2025-03-01"

    # Year boundary Jan 1
    jan_1 = date(2026, 1, 1)
    yest = resolver.resolve(question="Sales yesterday", now=jan_1)
    assert yest is not None
    assert yest.start_date == "2025-12-31"
    assert yest.end_date_exclusive == "2026-01-01"

    dec_last_month = resolver.resolve(question="Sales last month", now=jan_1)
    assert dec_last_month is not None
    assert dec_last_month.start_date == "2025-12-01"
    assert dec_last_month.end_date_exclusive == "2026-01-01"


def test_timezone_handling():
    # 2026-05-10 20:00 UTC is 2026-05-11 01:30 IST (Asia/Kolkata, +05:30)
    utc_dt = datetime(2026, 5, 10, 20, 0, tzinfo=timezone.utc)
    ist_resolver = DateResolver(timezone="Asia/Kolkata")
    utc_resolver = DateResolver(timezone="UTC")

    ist_today = ist_resolver.resolve(question="Events today", now=utc_dt)
    utc_today = utc_resolver.resolve(question="Events today", now=utc_dt)

    assert ist_today is not None and ist_today.start_date == "2026-05-11"
    assert utc_today is not None and utc_today.start_date == "2026-05-10"


def test_missing_and_ambiguous_date_columns():
    resolver = DateResolver(timezone="Asia/Kolkata")

    # Missing date columns
    no_dates_schema = DatabaseSchema(
        database="clarivo",
        schema_name="public",
        extracted_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        tables=[
            TableInfo(
                schema_name="public",
                table_name="products",
                columns=[ColumnInfo(name="product_id", data_type="text", is_nullable=False)],
            )
        ],
    )
    missing_res = resolver.resolve(
        question="Show products last month",
        schema=no_dates_schema,
        now=date(2026, 5, 1),
    )
    assert missing_res is not None
    assert missing_res.requires_clarification is True
    assert missing_res.date_column is None

    # Ambiguous date columns
    multi_date_schema = _schema_with_dates(
        ("shipments", "purchased_at"),
        ("shipments", "delivered_at"),
    )
    ambig_res = resolver.resolve(
        question="Show shipments last month",
        schema=multi_date_schema,
        now=date(2026, 5, 1),
    )
    assert ambig_res is not None
    assert ambig_res.requires_clarification is True
    assert set(ambig_res.candidate_columns) == {"shipments.purchased_at", "shipments.delivered_at"}

    # Disambiguated by question keyword
    disambig_res = resolver.resolve(
        question="Show shipments delivered last month",
        schema=multi_date_schema,
        now=date(2026, 5, 1),
    )
    assert disambig_res is not None
    assert disambig_res.requires_clarification is False
    assert disambig_res.date_column == "shipments.delivered_at"


def test_no_date_restriction_and_resolved_slots():
    resolver = DateResolver(timezone="Asia/Kolkata")
    schema = _schema_with_dates(("invoices", "issued_at"))

    no_date = resolver.resolve(question="Show top 5 products by price", schema=schema)
    assert no_date is None

    from_slot = resolver.resolve(
        question="Show total invoices",
        schema=schema,
        resolved_slots={
            "year": SlotData(slot_name="year", slot_value="2025"),
        },
        semantic_mappings=[
            SemanticMapping(term="issued", mapped_columns=["invoices.issued_at"])
        ],
        now=date(2026, 5, 1),
    )
    assert from_slot is not None
    assert from_slot.start_date == "2025-01-01"
    assert from_slot.end_date_exclusive == "2026-01-01"
    assert from_slot.date_column == "invoices.issued_at"


def test_purchase_date_default_when_schema_supports_it():
    resolver = DateResolver(timezone="Asia/Kolkata")
    anchor = date(2026, 5, 15)

    olist_schema = _schema_with_dates(
        ("orders", "order_purchase_timestamp"),
        ("orders", "order_approved_at"),
        ("orders", "order_delivered_customer_date"),
        ("order_reviews", "review_creation_date"),
    )
    olist_res = resolver.resolve(
        question="Total sales last month",
        schema=olist_schema,
        now=anchor,
    )
    assert olist_res is not None
    assert olist_res.requires_clarification is False
    assert olist_res.date_column == "orders.order_purchase_timestamp"

    generic_schema = _schema_with_dates(
        ("orders", "order_date"),
        ("orders", "shipped_date"),
        ("orders", "created_at"),
    )
    generic_res = resolver.resolve(
        question="Show revenue this year",
        schema=generic_schema,
        now=anchor,
    )
    assert generic_res is not None
    assert generic_res.requires_clarification is False
    assert generic_res.date_column == "orders.order_date"


def test_purchase_date_default_handles_missing_purchase_column_safely():
    resolver = DateResolver(timezone="Asia/Kolkata")
    anchor = date(2026, 5, 15)

    non_purchase_schema = _schema_with_dates(
        ("invoices", "issued_at"),
        ("invoices", "due_at"),
    )
    res = resolver.resolve(
        question="Total sales last month",
        schema=non_purchase_schema,
        now=anchor,
    )
    assert res is not None
    assert res.requires_clarification is True
    assert res.date_column is None
    assert set(res.candidate_columns) == {"invoices.issued_at", "invoices.due_at"}


def test_explicit_date_column_detection_and_no_invented_columns():
    resolver = DateResolver(timezone="Asia/Kolkata")
    anchor = date(2026, 5, 15)

    schema = _schema_with_dates(
        ("sales", "purchase_date"),
        ("sales", "order_date"),
        ("sales", "sales_date"),
        ("transactions", "transaction_date"),
        ("users", "created_at"),
    )

    for col_ref, expected in [
        ("purchase_date", "sales.purchase_date"),
        ("order_date", "sales.order_date"),
        ("sales_date", "sales.sales_date"),
        ("transaction_date", "transactions.transaction_date"),
        ("created_at", "users.created_at"),
        ("created at", "users.created_at"),
    ]:
        res = resolver.resolve(
            question=f"Show records by {col_ref} last month",
            schema=schema,
            now=anchor,
        )
        assert res is not None
        assert res.requires_clarification is False
        assert res.date_column == expected

    # Mentioning a column name that does not exist in the schema must not invent it.
    nonexistent_schema = _schema_with_dates(
        ("events", "occurred_at"),
        ("events", "processed_at"),
    )
    nonexistent_res = resolver.resolve(
        question="Show events by purchase_date last month",
        schema=nonexistent_schema,
        now=anchor,
    )
    assert nonexistent_res is not None
    assert nonexistent_res.date_column != "events.purchase_date"
    assert nonexistent_res.requires_clarification is True
    assert set(nonexistent_res.candidate_columns) == {
        "events.occurred_at",
        "events.processed_at",
    }

