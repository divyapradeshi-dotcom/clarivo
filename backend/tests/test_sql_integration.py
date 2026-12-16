from datetime import datetime, timezone

import pytest

from app.config import get_settings
from app.llm.factory import get_llm_provider
from app.schemas.schema_models import ColumnInfo, DatabaseSchema, TableInfo
from app.sql.generator_service import SQLGeneratorService

pytestmark = pytest.mark.integration


def _has_real_gemini_key() -> bool:
    key = get_settings().GEMINI_API_KEY
    return bool(key and key.strip() and key.strip() != "your_gemini_api_key")


@pytest.mark.skipif(not _has_real_gemini_key(), reason="GEMINI_API_KEY is not configured.")
def test_real_gemini_sql_generation_integration():
    schema = DatabaseSchema(
        database="clarivo",
        schema_name="public",
        extracted_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        tables=[
            TableInfo(
                schema_name="public",
                table_name="products",
                primary_key=["product_id"],
                columns=[
                    ColumnInfo(name="product_id", data_type="integer", is_nullable=False, is_primary_key=True),
                    ColumnInfo(name="product_name", data_type="text", is_nullable=False),
                    ColumnInfo(name="price", data_type="numeric", is_nullable=False),
                ],
            )
        ],
    )
    service = SQLGeneratorService(
        provider=get_llm_provider(),
        schema_provider=lambda _s: schema,
    )
    result = service.generate(
        question="Show the top 5 most expensive products",
        check_clarification=False,
    )
    assert result.requires_clarification is False
    assert "products" in result.sql.lower()
    assert result.sql.strip().upper().startswith("SELECT")
