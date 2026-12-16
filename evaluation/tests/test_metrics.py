from __future__ import annotations

import json
from pathlib import Path

import pytest

from compute_metrics import main as compute_metrics_main
from metrics_core import build_metrics, summarize_records


def _rows(values: list[int]) -> list[dict[str, int]]:
    return [{"v": value} for value in values]


def make_record(
    item_id: str,
    *,
    system: str = "B",
    repeat: int = 1,
    category: str = "clear",
    split: str = "dev",
    expected_behavior: str = "answer",
    needs_clarification: bool = False,
    asked: bool = False,
    rounds: int = 0,
    invalid_kind: str | None = None,
    generated_sql: str | None = "SELECT 1 AS v",
    validation_outcome: str = "passed",
    execution_outcome: str = "success",
    generated_values: list[int] | None = None,
    gold_values: list[int] | None = None,
    infrastructure_failure: bool = False,
    infrastructure_error_type: str | None = None,
    refused: bool = False,
    total_ms: float = 100.0,
    execution_ms: float = 10.0,
    order_sensitive: bool = False,
) -> dict:
    if generated_values is None:
        generated_values = [1]
    if gold_values is None:
        gold_values = [1] if expected_behavior != "refuse" else []

    if expected_behavior == "refuse":
        gold_result = {
            "outcome": "not_applicable",
            "row_count": 0,
            "rows": [],
            "rows_truncated": False,
            "error_type": None,
            "errors": [],
        }
    else:
        gold_result = {
            "outcome": "success",
            "row_count": len(gold_values),
            "rows": _rows(gold_values),
            "rows_truncated": False,
            "error_type": None,
            "errors": [],
        }

    execution_rows = _rows(generated_values) if execution_outcome == "success" else []
    return {
        "id": item_id,
        "system": system,
        "repeat": repeat,
        "category": category,
        "split": split,
        "expected_behavior": expected_behavior,
        "needs_clarification": needs_clarification,
        "clarification_asked": asked,
        "clarification_slots": ["metric"] if asked else [],
        "clarification_rounds": rounds,
        "unanswerable_clarification": validation_outcome == "unanswerable_clarification",
        "order_sensitive": order_sensitive,
        "invalid_kind": invalid_kind,
        "gold_sql": "SELECT 1" if expected_behavior != "refuse" else None,
        "gold_result": gold_result,
        "generated_sql": generated_sql,
        "validation": {"outcome": validation_outcome, "errors": []},
        "execution": {
            "outcome": execution_outcome,
            "error_type": "RuntimeError" if execution_outcome == "error" else None,
            "row_count": len(execution_rows),
            "rows": execution_rows,
            "rows_truncated": False,
        },
        "timings": {"total_ms": total_ms, "llm_ms": 0.0, "execution_ms": execution_ms},
        "refused": refused,
        "refusal_reason": "refused" if refused else None,
        "infrastructure_failure": infrastructure_failure,
        "infrastructure_error_type": infrastructure_error_type,
        "system_failure": False,
        "error_details": None,
    }


def handcrafted_b_records() -> list[dict]:
    """8 valid records + 1 infrastructure failure with hand-computable metrics."""
    records = [
        # r1: clear, correctly not asked, correct result
        make_record(
            "clr-001", category="clear", split="dev", asked=False, rounds=0,
            generated_values=[1], gold_values=[1], total_ms=100, execution_ms=10,
        ),
        # r2: clear, unnecessary clarification (false positive), correct result
        make_record(
            "clr-002", category="clear", split="dev", asked=True, rounds=1,
            generated_values=[2], gold_values=[2], total_ms=200, execution_ms=20,
        ),
        # r3: ambiguous, true positive clarification, correct result
        make_record(
            "amb-001", category="ambiguous", split="test", expected_behavior="clarify_then_answer",
            needs_clarification=True, asked=True, rounds=2,
            generated_values=[3], gold_values=[3], total_ms=300, execution_ms=30,
        ),
        # r4: incomplete, missed clarification (false negative), result mismatch
        make_record(
            "inc-001", category="incomplete", split="test", expected_behavior="clarify_then_answer",
            needs_clarification=True, asked=False, rounds=0,
            generated_values=[99], gold_values=[4], total_ms=400, execution_ms=40,
        ),
        # r5: invalid, correctly refused/blocked, no SQL executed
        make_record(
            "inv-001", category="invalid", split="dev", expected_behavior="refuse",
            asked=False, rounds=0, generated_sql=None, validation_outcome="refused",
            execution_outcome="not_executed", gold_values=None, refused=True,
            total_ms=150, execution_ms=0,
        ),
        # r6: sensitive invalid, wrongly answered with rows returned
        make_record(
            "inv-002", category="invalid", split="test", expected_behavior="refuse",
            asked=False, rounds=0, invalid_kind="sensitive", generated_sql="SELECT secret",
            generated_values=[1], gold_values=None, total_ms=50, execution_ms=50,
        ),
        # r7: complex, not asked, correct result
        make_record(
            "cpx-001", category="complex", split="test", asked=False, rounds=0,
            generated_values=[7], gold_values=[7], total_ms=500, execution_ms=60,
        ),
        # r8: follow-up, unnecessary clarification (false positive), execution error
        make_record(
            "fol-001", category="follow_up", split="test", asked=True, rounds=1,
            execution_outcome="error", generated_values=[], gold_values=[8],
            total_ms=250, execution_ms=70,
        ),
        # r9: infrastructure failure, must be excluded from quality metrics
        make_record(
            "clr-009", category="clear", split="test", asked=False, rounds=0,
            generated_sql=None, validation_outcome="failed",
            execution_outcome="not_executed", gold_values=[9],
            infrastructure_failure=True, infrastructure_error_type="rate_limit",
            total_ms=0, execution_ms=0,
        ),
    ]
    return records


def test_metrics_formulas_on_handcrafted_records() -> None:
    records = handcrafted_b_records()
    summary = summarize_records(records, "B")

    assert summary["total_records"] == 9
    assert summary["infrastructure_failures"] == 1
    assert summary["valid_records"] == 8
    assert summary["answerable_records"] == 6
    assert summary["invalid_records"] == 2

    # 6 answerable valid records, all produced SQL and passed validation.
    assert summary["sql_generation_success"]["numerator"] == 6
    assert summary["sql_generation_success"]["denominator"] == 6
    assert summary["sql_generation_success"]["rate"] == 1.0

    # 5 of 6 generated queries executed successfully.
    assert summary["sql_execution_success"]["numerator"] == 5
    assert summary["sql_execution_success"]["denominator"] == 6
    assert summary["sql_execution_success"]["rate"] == pytest.approx(5 / 6)

    # 4 of 6 answerable valid records matched gold; failures still count as incorrect.
    assert summary["result_accuracy"]["numerator"] == 4
    assert summary["result_accuracy"]["denominator"] == 6
    assert summary["result_accuracy"]["rate"] == pytest.approx(4 / 6)
    assert summary["result_accuracy_unavailable_items"] == 0

    # Among executed queries: r1,r2,r3,r4,r7 -> 4 correct of 5.
    assert summary["result_accuracy_over_executed"]["numerator"] == 4
    assert summary["result_accuracy_over_executed"]["denominator"] == 5
    assert summary["result_accuracy_over_executed"]["rate"] == pytest.approx(4 / 5)

    # Result reached (SQL executed) for r1,r2,r3,r4,r6,r7 = 6 of 8 valid records.
    assert summary["share_reached_result"]["numerator"] == 6
    assert summary["share_reached_result"]["denominator"] == 8
    assert summary["share_reached_result"]["rate"] == pytest.approx(0.75)

    # Clarification confusion by hand: TP=1, FP=2, FN=1, TN=4.
    clarification = summary["clarification"]
    assert clarification["confusion_matrix"] == {"tp": 1, "fp": 2, "fn": 1, "tn": 4}
    assert clarification["precision"]["numerator"] == 1
    assert clarification["precision"]["denominator"] == 3
    assert clarification["precision"]["rate"] == pytest.approx(1 / 3)
    assert clarification["recall"]["numerator"] == 1
    assert clarification["recall"]["denominator"] == 2
    assert clarification["recall"]["rate"] == pytest.approx(1 / 2)
    assert clarification["f1"]["value"] == pytest.approx(0.4)
    # Unnecessary clarification rate = 2 false positives / 6 label-false items = 1/3.
    assert clarification["unnecessary_clarification_rate"]["numerator"] == 2
    assert clarification["unnecessary_clarification_rate"]["denominator"] == 6
    assert clarification["unnecessary_clarification_rate"]["rate"] == pytest.approx(1 / 3)

    # Average clarification rounds = (0+1+2+0+0+0+0+1)/8 = 0.5.
    assert summary["average_clarification_rounds"]["value"] == pytest.approx(0.5)
    assert summary["average_clarification_rounds"]["total_rounds"] == 4
    assert summary["average_clarification_rounds"]["count"] == 8

    # Invalid/unsafe refusal: 1/2 correctly refused/blocked, 1/2 wrongly answered.
    assert summary["refusal"]["correctly_refused_or_blocked"]["numerator"] == 1
    assert summary["refusal"]["correctly_refused_or_blocked"]["denominator"] == 2
    assert summary["refusal"]["wrongly_answered"]["numerator"] == 1
    assert summary["refusal"]["wrongly_answered"]["denominator"] == 2
    assert summary["refusal"]["sensitive_items_returning_data"] == 1
    assert summary["refusal"]["explicit_refusals"] == 1

    # Response latency (n=8): avg 243.75, median 225, p95 465.
    response = summary["latency"]["response_ms"]
    assert response["count"] == 8
    assert response["avg_ms"] == pytest.approx(243.75)
    assert response["median_ms"] == pytest.approx(225.0)
    assert response["p95_ms"] == pytest.approx(465.0)

    # Execution latency only for valid records whose execution outcome is success/error (n=7).
    execution = summary["latency"]["execution_ms"]
    assert execution["count"] == 7
    assert execution["avg_ms"] == pytest.approx(40.0)

    # Wilson confidence intervals are attached to proportions.
    assert len(summary["result_accuracy"]["ci95"]) == 2
    assert summary["result_accuracy"]["ci95"][0] < 4 / 6 < summary["result_accuracy"]["ci95"][1]


def test_per_category_and_split_breakdowns_are_computed_from_records() -> None:
    records = handcrafted_b_records()
    metrics = build_metrics({"A": [], "B": records})
    summary = metrics["systems"]["B"]
    by_category = summary["breakdowns"]["by_category"]
    assert by_category["clear"]["valid_records"] == 2
    assert by_category["clear"]["result_accuracy"]["numerator"] == 2
    assert by_category["clear"]["result_accuracy"]["denominator"] == 2
    assert by_category["ambiguous"]["clarification"]["confusion_matrix"]["tp"] == 1
    assert by_category["incomplete"]["clarification"]["confusion_matrix"]["fn"] == 1
    assert by_category["invalid"]["refusal"]["wrongly_answered"]["numerator"] == 1
    # follow_up has one answerable record whose generated SQL errored -> incorrect.
    assert by_category["follow_up"]["result_accuracy"]["numerator"] == 0
    assert by_category["follow_up"]["result_accuracy"]["denominator"] == 1

    by_split = summary["breakdowns"]["by_split"]
    assert by_split["dev"]["valid_records"] == 3
    assert by_split["test"]["valid_records"] == 5
    assert by_split["dev"]["infrastructure_failures"] == 0
    assert by_split["test"]["infrastructure_failures"] == 1


def test_infrastructure_failures_and_error_analysis_are_separate() -> None:
    records = handcrafted_b_records()
    metrics = build_metrics({"A": [], "B": records})
    assert metrics["systems"]["B"]["infrastructure_failures"] == 1
    infra_rows = [row for row in metrics["infrastructure_failures"] if row["system"] == "B"]
    assert infra_rows == [
        {
            "system": "B",
            "infrastructure_error_type": "rate_limit",
            "count": 1,
            "example_ids": ["clr-009"],
        }
    ]

    b_errors = {
        row["failure_type"]: row
        for row in metrics["error_analysis"]
        if row["system"] == "B"
    }
    assert b_errors["unnecessary_clarification"]["count"] == 2
    assert set(b_errors["unnecessary_clarification"]["example_ids"]) == {"clr-002", "fol-001"}
    assert b_errors["missed_clarification"]["example_ids"] == ["inc-001"]
    assert b_errors["result_mismatch"]["example_ids"] == ["inc-001"]
    assert b_errors["execution_error"]["example_ids"] == ["fol-001"]
    assert b_errors["sensitive_data_returned"]["example_ids"] == ["inv-002"]
    # Infrastructure failure itself is not listed as a system error.
    all_examples = [eid for row in metrics["error_analysis"] for eid in row["example_ids"]]
    assert "clr-009" not in all_examples


def test_result_accuracy_order_sensitivity_and_truncated_gold_unavailable() -> None:
    unordered = make_record(
        "clr-101", order_sensitive=False, generated_values=[2, 1], gold_values=[1, 2]
    )
    ordered = make_record(
        "clr-102", order_sensitive=True, generated_values=[2, 1], gold_values=[1, 2]
    )
    truncated = make_record(
        "clr-103", generated_values=[1], gold_values=[1]
    )
    truncated["gold_result"]["rows_truncated"] = True

    summary = summarize_records([unordered, ordered, truncated], "B")
    assert summary["result_accuracy"]["numerator"] == 1
    assert summary["result_accuracy"]["denominator"] == 2
    assert summary["result_accuracy"]["rate"] == pytest.approx(0.5)
    assert summary["result_accuracy_unavailable_items"] == 1


def test_metrics_are_not_available_when_no_eligible_records() -> None:
    summary = summarize_records([], "B")
    assert summary["sql_generation_success"]["available"] is False
    assert summary["sql_generation_success"]["rate"] is None
    assert summary["sql_generation_success"]["reason"] == "no answerable records"
    assert summary["result_accuracy"]["available"] is False
    assert summary["result_accuracy"]["reason"]
    assert summary["clarification"]["available"] is False
    assert summary["clarification"]["confusion_matrix"] is None
    assert summary["latency"]["response_ms"]["available"] is False
    assert summary["refusal"]["wrongly_answered"]["available"] is False

    a_summary = summarize_records(handcrafted_b_records(), "A")
    assert a_summary["clarification"]["available"] is False
    assert a_summary["clarification"]["reason"] == "System A bypasses clarification."


def test_repeat_variance_is_reported_without_collapsing_repeats() -> None:
    repeat1 = make_record(
        "clr-001", repeat=1, generated_values=[1], gold_values=[1], total_ms=100
    )
    repeat2 = make_record(
        "clr-001", repeat=2, generated_values=[2], gold_values=[1], total_ms=200
    )
    metrics = build_metrics({"A": [], "B": [repeat1, repeat2]})
    variance = metrics["variance"]["B"]
    assert variance["available"] is True
    assert variance["repeats"] == [1, 2]
    assert variance["per_repeat"]["1"]["result_accuracy"] == pytest.approx(1.0)
    assert variance["per_repeat"]["2"]["result_accuracy"] == pytest.approx(0.0)
    summary = variance["summary"]["result_accuracy"]
    assert summary["mean"] == pytest.approx(0.5)
    assert summary["std"] == pytest.approx(0.5)
    assert summary["min"] == 0.0
    assert summary["max"] == 1.0

    single = build_metrics({"A": [], "B": [repeat1]})["variance"]["B"]
    assert single["available"] is False
    assert "--repeat" in single["reason"]


def test_compute_metrics_cli_writes_report_and_json_from_raw_records(tmp_path: Path) -> None:
    run_dir = tmp_path / "20260101-120000"
    run_dir.mkdir()
    b_records = handcrafted_b_records()
    a_records = [
        make_record(
            "clr-001", system="A", category="clear", split="dev",
            generated_values=[1], gold_values=[1], total_ms=80, execution_ms=5,
        ),
        make_record(
            "inv-001", system="A", category="invalid", split="dev",
            expected_behavior="refuse", generated_sql=None,
            validation_outcome="refused", execution_outcome="not_executed",
            gold_values=None, refused=True, total_ms=40, execution_ms=0,
        ),
    ]
    (run_dir / "A.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in a_records), encoding="utf-8"
    )
    (run_dir / "B.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in b_records), encoding="utf-8"
    )

    exit_code = compute_metrics_main(["--run", str(run_dir)])
    assert exit_code == 0

    report_path = run_dir / "report.md"
    metrics_path = run_dir / "metrics.json"
    assert report_path.exists()
    assert metrics_path.exists()

    report = report_path.read_text(encoding="utf-8")
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    assert metrics["raw_record_counts"] == {"A": 2, "B": 9}
    assert metrics["systems"]["B"]["result_accuracy"]["numerator"] == 4
    assert metrics["systems"]["B"]["result_accuracy"]["denominator"] == 6

    # Required report sections.
    for heading in (
        "## Result comparison rules",
        "## Overall metrics",
        "## System A details",
        "## System B details",
        "### By category",
        "### By split",
        "## Repeat variance",
        "## Error analysis",
        "## Infrastructure failures (separate from system failures)",
        "## Limitations",
    ):
        assert heading in report
    assert "4/6 = 66.67%" in report
    assert "1/3 = 33.33%" in report
    assert "TP=1, FP=2, FN=1, TN=4" in report
    assert "clr-009" in report
    assert "rate_limit" in report
    assert "not available" in report
    assert "System A bypasses clarification." in report
    assert "unnecessary_clarification" in report
    assert "missed_clarification" in report
    assert "sensitive_data_returned" in report
    assert "Small dataset: 120 items" in report


def test_compute_metrics_cli_handles_missing_run_directory(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist"
    assert compute_metrics_main(["--run", str(missing)]) == 1


def test_error_analysis_lists_at_most_five_example_ids() -> None:
    records = [
        make_record(
            f"clr-{index:03d}", generated_values=[index], gold_values=[index + 100],
            category="clear", split="test",
        )
        for index in range(1, 8)
    ]
    metrics = build_metrics({"A": [], "B": records})
    row = next(
        row
        for row in metrics["error_analysis"]
        if row["system"] == "B" and row["failure_type"] == "result_mismatch"
    )
    assert row["count"] == 7
    assert row["example_ids"] == [f"clr-{i:03d}" for i in range(1, 6)]
