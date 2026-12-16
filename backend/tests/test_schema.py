from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database.business_db import business_engine
from app.services.schema_cache import schema_cache
from app.services.schema_extractor import extract_database_schema
from app.services.schema_formatter import format_schema_for_llm


def test_extract_schema_matches_real_postgres(business_db: Session) -> None:
    """Extracted schema must dynamically match tables, columns, PKs, FKs, and indexes in PostgreSQL."""
    expected_tables = set(
        business_db.execute(
            text(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_type = 'BASE TABLE'
                """
            )
        )
        .scalars()
        .all()
    )
    assert len(expected_tables) > 0

    extracted = extract_database_schema(
        engine=business_engine,
        database_name="clarivo",
        schema_name="public",
    )

    extracted_tables = {t.table_name: t for t in extracted.tables}
    assert set(extracted_tables.keys()) == expected_tables

    # Verify columns for every discovered table match information_schema.columns
    for table_name, table_info in extracted_tables.items():
        expected_cols = (
            business_db.execute(
                text(
                    """
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                      AND table_name = :table_name
                    ORDER BY ordinal_position
                    """
                ),
                {"table_name": table_name},
            )
            .scalars()
            .all()
        )
        assert [c.name for c in table_info.columns] == expected_cols

    # Verify composite primary key and foreign keys on order_items
    order_items = extracted_tables["order_items"]
    assert order_items.primary_key == ["order_id", "order_item_id"]
    fk_targets = {
        tuple(fk.columns): (fk.referenced_table, tuple(fk.referenced_columns))
        for fk in order_items.foreign_keys
    }
    assert fk_targets[("order_id",)] == ("orders", ("order_id",))
    assert fk_targets[("product_id",)] == ("products", ("product_id",))
    assert fk_targets[("seller_id",)] == ("sellers", ("seller_id",))

    # Verify indexes are captured
    orders_indexes = {idx.index_name for idx in extracted_tables["orders"].indexes}
    assert "idx_orders_customer" in orders_indexes

    # Verify relationships match foreign keys across tables
    rel_pairs = {
        (rel.from_table, tuple(rel.from_columns), rel.to_table, tuple(rel.to_columns))
        for rel in extracted.relationships
    }
    assert ("orders", ("customer_id",), "customers", ("customer_id",)) in rel_pairs
    assert ("order_reviews", ("order_id",), "orders", ("order_id",)) in rel_pairs


def test_format_schema_for_llm() -> None:
    """LLM-friendly formatter produces readable tables, columns, and relationships."""
    extracted = extract_database_schema(
        engine=business_engine,
        database_name="clarivo",
        schema_name="public",
    )
    formatted = format_schema_for_llm(extracted)

    assert "DATABASE: clarivo (SCHEMA: public)" in formatted
    assert "TABLE: customers" in formatted
    assert "TABLE: orders" in formatted
    assert "PRIMARY KEY" in formatted
    assert "FOREIGN KEY -> customers.customer_id" in formatted
    assert "RELATIONSHIPS:" in formatted
    assert "- orders.customer_id -> customers.customer_id" in formatted


def test_schema_api_endpoints_and_caching(client: TestClient) -> None:
    """GET /api/schema, GET /api/schema/formatted, and POST /api/schema/refresh work with caching."""
    schema_cache.clear()

    # 1. GET /api/schema
    resp1 = client.get("/api/schema")
    assert resp1.status_code == 200
    data1 = resp1.json()
    assert data1["database"] == "clarivo"
    assert data1["schema_name"] == "public"
    assert len(data1["tables"]) >= 9
    assert len(data1["relationships"]) >= 5
    first_extracted_at = data1["extracted_at"]

    # 2. Second GET /api/schema should hit cache (same extracted_at)
    resp2 = client.get("/api/schema")
    assert resp2.status_code == 200
    assert resp2.json()["extracted_at"] == first_extracted_at

    # 3. GET /api/schema/formatted should return cached formatted text
    fmt_resp = client.get("/api/schema/formatted")
    assert fmt_resp.status_code == 200
    fmt_data = fmt_resp.json()
    assert fmt_data["database"] == "clarivo"
    assert fmt_data["schema_name"] == "public"
    assert fmt_data["extracted_at"] == first_extracted_at
    assert "DATABASE: clarivo (SCHEMA: public)" in fmt_data["formatted_schema"]
    assert "RELATIONSHIPS:" in fmt_data["formatted_schema"]

    # 4. POST /api/schema/refresh should regenerate cache with a newer timestamp
    refresh_resp = client.post("/api/schema/refresh")
    assert refresh_resp.status_code == 200
    refresh_data = refresh_resp.json()
    assert refresh_data["status"] == "refreshed"
    assert refresh_data["table_count"] == len(data1["tables"])
    assert refresh_data["relationship_count"] == len(data1["relationships"])
    assert refresh_data["extracted_at"] != first_extracted_at

    # 5. Subsequent GET /api/schema/formatted reflects refreshed timestamp
    fmt_resp2 = client.get("/api/schema/formatted")
    assert fmt_resp2.status_code == 200
    assert fmt_resp2.json()["extracted_at"] == refresh_data["extracted_at"]


def test_schema_api_missing_or_restricted_schema(client: TestClient) -> None:
    """Requesting a nonexistent or restricted schema returns 404."""
    resp = client.get("/api/schema", params={"schema": "does_not_exist"})
    assert resp.status_code == 404

    resp_app = client.get("/api/schema", params={"schema": "app"})
    assert resp_app.status_code == 404
