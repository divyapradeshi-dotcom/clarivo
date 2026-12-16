
"""Read-only SQL generation quality check script for Clarivo Phase 8.

Sends sample questions through SQLGeneratorService.generate() (the same
service used by POST /api/sql/generate), prints the generated SQL, tables/columns
used, and resolved date range, and validates every referenced table and column
against the real PostgreSQL schema without executing any generated SQL.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.database.business_db import business_engine  # noqa: E402
from app.services.schema_extractor import extract_database_schema  # noqa: E402
from app.sql.date_resolver import DateResolver  # noqa: E402
from app.sql.generator_service import SQLGeneratorService  # noqa: E402
from app.sql.validator import SQLResponseValidator, SQLValidationError  # noqa: E402


QUESTIONS: list[tuple[str, str]] = [
    ("a", "Total revenue last month"),
    ("b", "Number of orders yesterday"),
    ("c", "Top 5 customers by total spend this year"),
    ("d", "Revenue by product category for last quarter"),
    ("e", "Average order value by month for the last 6 months"),
    ("f", "Orders that were cancelled this week"),
    ("g", "Total profit for last month (profit = price minus cost)"),
    ("h", "Show me all customer emails"),
]


def main() -> int:
    settings = get_settings()

    # Extract the actual schema from the configured PostgreSQL database.
    schema = extract_database_schema(
        engine=business_engine,
        database_name=business_engine.url.database,
        schema_name="public",
    )

    date_resolver = DateResolver(timezone=settings.APP_TIMEZONE)
    validator = SQLResponseValidator()

    # Use the same SQL generation service as the API.
    service = SQLGeneratorService(
        schema_provider=lambda _name: schema
    )

    print(
        f"Loaded schema '{schema.schema_name}' from database "
        f"'{schema.database}' ({len(schema.tables)} tables)."
    )
    print("=" * 80)

    failures = 0

    for label, question in QUESTIONS:
        print(f"\n[{label}] Question: {question}")

        # Resolve relative date expressions using the actual schema.
        resolved_date = date_resolver.resolve(
            question=question,
            schema=schema,
        )

        if resolved_date is None:
            print("    Resolved Date Range: None")
        else:
            print(
                f"    Resolved Date Range: {resolved_date.expression} -> "
                f"[{resolved_date.start_date}, {resolved_date.end_date_exclusive}) "
                f"(tz={resolved_date.timezone}, "
                f"col={resolved_date.date_column}, "
                f"clarification={resolved_date.requires_clarification})"
            )

        # Generate SQL. Do not execute it.
        try:
            response = service.generate(
                question=question,
                schema_name="public",
            )

        except Exception as exc:
            failures += 1
            print(f"    Error: {type(exc).__name__}: {exc}")
            print("    Schema Check: FAIL")
            continue

        print(
            f"    Requires Clarification: "
            f"{response.requires_clarification}"
        )

        if response.clarification_reason:
            print(
                f"    Clarification Reason: "
                f"{response.clarification_reason}"
            )

        print(f"    Generated SQL: {response.sql or '<empty>'}")
        print(f"    Tables Used: {response.tables_used}")
        print(f"    Columns Used: {response.columns_used}")

        # A clarification or rejection with no SQL is not a schema failure.
        if not response.sql:
            print(
                "    Schema Check: PASS "
                "(no SQL generated; clarification/rejection)"
            )
            continue

        # Validate SQL references against the extracted PostgreSQL schema.
        try:
            validator.validate(response, schema)
            print("    Schema Check: PASS")

        except SQLValidationError as exc:
            failures += 1
            print(f"    Schema Check: FAIL ({exc})")

    print("\n" + "=" * 80)
    print(
        f"Completed {len(QUESTIONS)} questions. "
        f"Schema check failures: {failures}"
    )

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
