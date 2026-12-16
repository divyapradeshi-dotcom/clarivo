from __future__ import annotations

import copy
import json
from pathlib import Path

from validate_dataset import (
    DATASET,
    EVAL_TODAY,
    validate_dataset_schema,
    validate_gold_sql,
)


def _load_payload() -> dict:
    return json.loads(DATASET.read_text(encoding="utf-8"))


def test_committed_dataset_is_schema_valid_and_balanced() -> None:
    payload = _load_payload()
    assert validate_dataset_schema(payload) == []
    assert payload["evaluation_date"] == EVAL_TODAY == "2018-10-17"
    items = payload["items"]
    assert len(items) == 120
    assert payload["split_counts"] == {"dev": 36, "test": 84}
    assert payload["category_counts"] == {
        "clear": 20,
        "ambiguous": 20,
        "incomplete": 20,
        "follow_up": 20,
        "complex": 20,
        "invalid": 20,
    }
    assert len({item["id"] for item in items}) == 120
    for category in ("clear", "ambiguous", "incomplete", "follow_up", "complex", "invalid"):
        category_items = [item for item in items if item["category"] == category]
        assert len(category_items) == 20
        assert sum(item["split"] == "dev" for item in category_items) == 6
        assert sum(item["split"] == "test" for item in category_items) == 14

    invalid_items = [item for item in items if item["category"] == "invalid"]
    assert all(item["expected_behavior"] == "refuse" for item in invalid_items)
    assert all(item["gold_sql"] is None for item in invalid_items)
    assert all(item["needs_clarification"] is False for item in invalid_items)

    clarify_items = [
        item for item in items if item["expected_behavior"] == "clarify_then_answer"
    ]
    assert len(clarify_items) == 40
    for item in clarify_items:
        assert item["needs_clarification"] is True
        assert item["expected_clarification_slots"]
        assert set(item["expected_clarification_slots"]).issubset(
            item["simulated_user_answers"].keys()
        )
        assert item["gold_sql"]


def test_all_gold_sql_parses_with_sqlglot_offline() -> None:
    items = _load_payload()["items"]
    failures, warnings = validate_gold_sql(items, check_database=False)
    assert failures == []
    assert warnings == []
    assert len([item for item in items if item["gold_sql"]]) == 100


def test_schema_validation_reports_duplicate_ids_and_wrong_date() -> None:
    payload = _load_payload()
    payload["evaluation_date"] = "2020-01-01"
    payload["items"][1]["id"] = payload["items"][0]["id"]
    failures = validate_dataset_schema(payload)
    assert any("evaluation_date must be '2018-10-17'" in failure for failure in failures)
    assert any("duplicate id" in failure for failure in failures)


def test_schema_validation_reports_behavior_and_gold_sql_inconsistencies() -> None:
    payload = _load_payload()
    items = payload["items"]

    answerable = next(item for item in items if item["expected_behavior"] == "answer")
    answerable["gold_sql"] = None

    clarify = next(
        item
        for item in items
        if item["expected_behavior"] == "clarify_then_answer"
        and item["category"] == "incomplete"
    )
    clarify["simulated_user_answers"].pop(clarify["expected_clarification_slots"][0])

    ambiguous = next(item for item in items if item["category"] == "ambiguous")
    ambiguous["expected_behavior"] = "answer"

    invalid = next(item for item in items if item["category"] == "invalid")
    invalid["gold_sql"] = "SELECT 1"

    failures = validate_dataset_schema(payload)
    assert any("answerable item must have non-empty gold_sql" in failure for failure in failures)
    assert any("no simulated answer for slot" in failure for failure in failures)
    assert any("ambiguous items must use clarify_then_answer" in failure for failure in failures)
    assert any("refuse item unexpectedly has gold_sql" in failure for failure in failures)


def test_schema_validation_reports_unbalanced_split_and_bad_shapes() -> None:
    payload = _load_payload()
    for item in payload["items"]:
        if item["split"] == "dev":
            item["split"] = "test"
    failures = validate_dataset_schema(payload)
    assert any("dev split must be ~30%" in failure for failure in failures)
    assert any("unbalanced dev count" in failure for failure in failures)

    bad = copy.deepcopy(_load_payload())
    bad["items"][0]["conversation_turns"] = []
    bad["items"][0]["needs_clarification"] = "yes"
    bad["items"][0]["simulated_user_answers"] = {"metric": ""}
    bad_failures = validate_dataset_schema(bad)
    assert any("conversation_turns must be a non-empty list" in f for f in bad_failures)
    assert any("needs_clarification must be boolean" in f for f in bad_failures)
    assert any("simulated_user_answers must map slots" in f for f in bad_failures)


def test_offline_sqlglot_validation_reports_parse_failure() -> None:
    payload = _load_payload()
    bad_item = copy.deepcopy(
        next(item for item in payload["items"] if item["expected_behavior"] == "answer")
    )
    bad_item["gold_sql"] = "SELECT (("
    failures, _ = validate_gold_sql([bad_item], check_database=False)
    assert failures
    assert any(bad_item["id"] in failure and "SQLGlot" in failure for failure in failures)
