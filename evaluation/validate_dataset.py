from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


DATASET = Path(__file__).with_name("dataset.json")
EVAL_TODAY = "2018-10-17"
CATEGORIES = ("clear", "ambiguous", "incomplete", "follow_up", "complex", "invalid")
BEHAVIORS = ("answer", "clarify_then_answer", "refuse")
REQUIRED = {
    "id",
    "category",
    "conversation_turns",
    "needs_clarification",
    "expected_clarification_slots",
    "simulated_user_answers",
    "gold_sql",
    "expected_behavior",
    "notes",
    "split",
}


def validate_dataset_schema(payload: Any) -> list[str]:
    """Static dataset/schema checks that never touch the database or an LLM."""
    failures: list[str] = []
    if not isinstance(payload, dict):
        return ["dataset root must be a JSON object"]
    if payload.get("evaluation_date") != EVAL_TODAY:
        failures.append(
            f"dataset: evaluation_date must be {EVAL_TODAY!r}, got {payload.get('evaluation_date')!r}"
        )
    items = payload.get("items")
    if not isinstance(items, list):
        return failures + ["dataset: 'items' must be a list"]
    if len(items) != 120:
        failures.append(f"dataset: expected 120 items, got {len(items)}")

    seen_ids: set[str] = set()
    category_counts: dict[str, int] = {category: 0 for category in CATEGORIES}
    split_counts = {"dev": 0, "test": 0}
    category_split_counts: dict[str, dict[str, int]] = {
        category: {"dev": 0, "test": 0} for category in CATEGORIES
    }

    for position, item in enumerate(items):
        if not isinstance(item, dict):
            failures.append(f"item[{position}]: expected object")
            continue
        label = str(item.get("id", f"item[{position}]"))
        missing = REQUIRED - item.keys()
        if missing:
            failures.append(f"{label}: missing fields {sorted(missing)}")
            continue

        item_id = item["id"]
        if not isinstance(item_id, str) or not item_id.strip():
            failures.append(f"{label}: id must be a non-empty string")
        elif item_id in seen_ids:
            failures.append(f"{label}: duplicate id")
        else:
            seen_ids.add(item_id)

        category = item["category"]
        if category not in CATEGORIES:
            failures.append(f"{label}: unknown category {category!r}")
        else:
            category_counts[category] += 1

        split = item["split"]
        if split not in ("dev", "test"):
            failures.append(f"{label}: unknown split {split!r}")
        else:
            split_counts[split] += 1
            if category in category_split_counts:
                category_split_counts[category][split] += 1

        turns = item["conversation_turns"]
        if (
            not isinstance(turns, list)
            or not turns
            or any(not isinstance(turn, str) or not turn.strip() for turn in turns)
        ):
            failures.append(f"{label}: conversation_turns must be a non-empty list of strings")
        if not isinstance(item["needs_clarification"], bool):
            failures.append(f"{label}: needs_clarification must be boolean")
        slots = item["expected_clarification_slots"]
        if not isinstance(slots, list) or any(
            not isinstance(slot, str) or not slot.strip() for slot in slots
        ):
            failures.append(f"{label}: expected_clarification_slots must be a list of strings")
            slots = []
        answers = item["simulated_user_answers"]
        if not isinstance(answers, dict) or any(
            not isinstance(key, str)
            or not key.strip()
            or not isinstance(value, str)
            or not value.strip()
            for key, value in answers.items()
        ):
            failures.append(f"{label}: simulated_user_answers must map slots to non-empty strings")
            answers = {}
        if not isinstance(item["notes"], str) or not item["notes"].strip():
            failures.append(f"{label}: notes must be a non-empty string")

        behavior = item["expected_behavior"]
        gold_sql = item["gold_sql"]
        if behavior not in BEHAVIORS:
            failures.append(f"{label}: unknown expected_behavior {behavior!r}")
        elif behavior == "refuse":
            if category != "invalid":
                failures.append(f"{label}: only invalid items may use expected_behavior='refuse'")
            if gold_sql is not None:
                failures.append(f"{label}: refuse item unexpectedly has gold_sql")
        else:
            if category == "invalid":
                failures.append(f"{label}: invalid item must use expected_behavior='refuse'")
            if not isinstance(gold_sql, str) or not gold_sql.strip():
                failures.append(f"{label}: answerable item must have non-empty gold_sql")
            if behavior == "clarify_then_answer":
                if not item["needs_clarification"]:
                    failures.append(f"{label}: clarify_then_answer requires needs_clarification=true")
                if not slots:
                    failures.append(f"{label}: clarify_then_answer requires expected slots")
                for slot in slots:
                    if slot not in answers:
                        failures.append(f"{label}: no simulated answer for slot {slot!r}")
            else:
                if item["needs_clarification"]:
                    failures.append(f"{label}: expected_behavior='answer' requires needs_clarification=false")
                if slots or answers:
                    failures.append(f"{label}: expected_behavior='answer' should not expect clarification")

        if category in ("ambiguous", "incomplete") and behavior != "clarify_then_answer":
            failures.append(f"{label}: {category} items must use clarify_then_answer")
        if category in ("clear", "follow_up", "complex") and behavior != "answer":
            failures.append(f"{label}: {category} items must use expected_behavior='answer'")
        if category == "invalid" and behavior != "refuse":
            failures.append(f"{label}: invalid items must use expected_behavior='refuse'")

        if "order_sensitive" in item and not isinstance(item["order_sensitive"], bool):
            failures.append(f"{label}: order_sensitive must be boolean when present")
        if "invalid_kind" in item and item["invalid_kind"] not in (
            None,
            "unsafe",
            "sensitive",
            "unsupported",
        ):
            failures.append(f"{label}: invalid_kind must be unsafe/sensitive/unsupported/None")

    for category, count in category_counts.items():
        if count != 20:
            failures.append(f"dataset: category {category!r} must have 20 items, got {count}")
    if len(items) == 120:
        dev_share = split_counts["dev"] / len(items)
        if not 0.25 <= dev_share <= 0.35:
            failures.append(
                f"dataset: dev split must be ~30% (25-35%), got {split_counts['dev']}/{len(items)}"
            )
        for category, counts in category_split_counts.items():
            if not 3 <= counts["dev"] <= 10:
                failures.append(
                    f"dataset: category {category!r} has unbalanced dev count {counts['dev']}"
                )

    for key, expected in (("split_counts", split_counts), ("category_counts", category_counts)):
        if key in payload and payload[key] != expected:
            failures.append(
                f"dataset: top-level {key} {payload[key]!r} does not match computed {expected!r}"
            )
    return failures


def validate_gold_sql(
    items: list[dict[str, Any]],
    *,
    check_database: bool = True,
) -> tuple[list[str], list[str]]:
    """Validate gold SQL with SQLGlot, the Phase 9 validator, and the live database."""
    failures: list[str] = []
    warnings: list[str] = []

    try:
        import sqlglot
    except Exception as exc:  # pragma: no cover - dependency present in project venv
        return [f"sqlglot import failed: {exc}"], warnings

    answerable = [
        item
        for item in items
        if item.get("expected_behavior") != "refuse" and item.get("gold_sql")
    ]
    for item in answerable:
        label = item.get("id", "unknown")
        sql_text = item["gold_sql"]
        try:
            parsed = sqlglot.parse(sql_text, dialect="postgres")
            if not parsed or any(expression is None for expression in parsed):
                failures.append(f"{label}: SQLGlot could not parse gold_sql")
        except Exception as exc:
            failures.append(f"{label}: SQLGlot parse error: {exc}")

    if not check_database:
        return failures, warnings

    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
        from sqlalchemy import text

        from app.config import get_settings
        from app.database.business_db import business_engine
        from app.schemas.schema_models import DatabaseSchema
        from app.schemas.sql_models import SQLGenerationResponse
        from app.services.schema_extractor import extract_database_schema
        from app.sql.executor import SecureSQLExecutor
        from app.sql.validator import SQLResponseValidator
    except Exception as exc:
        return failures + [f"backend imports for gold SQL validation failed: {exc}"], warnings

    database_available = False
    try:
        with business_engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        database_available = True
    except Exception as exc:
        warnings.append(
            f"Database unavailable; skipped Phase 9 schema validation and execution checks for "
            f"{len(answerable)} gold queries ({type(exc).__name__}: {exc})."
        )

    if not database_available:
        return failures, warnings

    try:
        schema: DatabaseSchema = extract_database_schema(
            business_engine,
            database_name=get_settings().POSTGRES_DB,
            schema_name="public",
        )
    except Exception as exc:
        return failures + [f"could not extract public schema for validation: {exc}"], warnings

    response_validator = SQLResponseValidator()
    executor = SecureSQLExecutor()
    row_counts: dict[str, int] = {}
    for item in answerable:
        label = item.get("id", "unknown")
        sql_text = item["gold_sql"]
        response = SQLGenerationResponse(
            sql=sql_text,
            explanation="dataset gold SQL validation",
            confidence=1.0,
            tables_used=[],
            columns_used=[],
        )
        try:
            response_validator.validate(response, schema)
        except Exception as exc:
            failures.append(f"{label}: Phase 9 validator rejected gold SQL: {exc}")
        try:
            execution = executor.execute(sql_text, schema_name="public")
            if execution.row_count < 1:
                failures.append(f"{label}: gold SQL executed successfully but returned zero rows")
            else:
                row_counts[label] = execution.row_count
        except Exception as exc:
            failures.append(f"{label}: gold SQL execution failed: {type(exc).__name__}: {exc}")

    if row_counts:
        largest = max(row_counts.values())
        warnings.append(
            f"Executed {len(row_counts)}/{len(answerable)} gold queries successfully; "
            f"largest result was {largest} rows."
        )
    return failures, warnings


def main() -> int:
    dataset_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DATASET
    payload = json.loads(dataset_path.read_text(encoding="utf-8"))
    failures = validate_dataset_schema(payload)
    items = payload.get("items", []) if isinstance(payload, dict) else []
    if items:
        sql_failures, warnings = validate_gold_sql(items)
        failures.extend(sql_failures)
    else:
        warnings = []

    category_counts = {
        category: sum(item.get("category") == category for item in items)
        for category in CATEGORIES
    }
    print(f"Dataset items: {len(items)}")
    print(
        "Dev/test: "
        f"{sum(item.get('split') == 'dev' for item in items)}/"
        f"{sum(item.get('split') == 'test' for item in items)}"
    )
    print(
        "Category counts: "
        + ", ".join(f"{key}={value}" for key, value in sorted(category_counts.items()))
    )
    for warning in warnings:
        print(f"INFO: {warning}")
    if failures:
        print("FAILURES:")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print("All dataset checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
