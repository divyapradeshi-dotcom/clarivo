"""Pure metric computation for the Phase 13 evaluation report."""

from __future__ import annotations

import statistics
from typing import Any

from eval_utils import compare_result_sets, percentile, wilson_interval


CATEGORIES = ("clear", "ambiguous", "incomplete", "follow_up", "complex", "invalid")
SPLITS = ("dev", "test")
COMPARISON_RULES = [
    "result accuracy compares executed gold_sql rows with the generated query rows; SQL text is never compared",
    "row order is ignored unless the dataset item marks order_sensitive=true (the question asks for ordering or a top-N ranking)",
    "duplicates are significant: rows are compared as multisets, not sets",
    "column aliases are ignored: row values are compared by column position",
    "numeric values (int/float/Decimal) are normalized to floats and compared with an absolute tolerance of 1e-6",
    "date/time values are normalized with isoformat and NULL equals only NULL",
    "primary result accuracy denominator: answerable non-infrastructure items whose gold result is available; validation/execution failures count as incorrect; items with truncated or unavailable gold results are excluded and reported separately",
    "SQL generation success denominator: answerable valid (non-infrastructure) records; numerator: generated SQL that passed validation",
    "SQL execution success denominator: generated SQL queries that passed validation and reached execution; numerator: execution outcome success (execution errors count as failures)",
    "share reaching a result denominator: all valid (non-infrastructure) records; numerator: records with generated SQL whose SQL execution succeeded",
]


def rate_metric(
    numerator: int,
    denominator: int,
    *,
    unavailable_reason: str | None = None,
) -> dict[str, Any]:
    if denominator <= 0:
        return {
            "available": False,
            "numerator": int(numerator),
            "denominator": int(denominator),
            "rate": None,
            "ci95": None,
            "reason": unavailable_reason or "no eligible items",
        }
    interval = wilson_interval(numerator, denominator)
    return {
        "available": True,
        "numerator": int(numerator),
        "denominator": int(denominator),
        "rate": round(numerator / denominator, 6),
        "ci95": [round(interval[0], 6), round(interval[1], 6)] if interval else None,
        "reason": None,
    }


def scalar_metric(value: float | None, reason: str | None = None) -> dict[str, Any]:
    if value is None:
        return {"available": False, "value": None, "reason": reason or "no eligible items"}
    return {"available": True, "value": round(float(value), 6), "reason": None}


def _result_status(record: dict[str, Any]) -> str:
    """Return 'correct', 'incorrect', or 'unavailable' for one record."""
    gold = record.get("gold_result") or {}
    if gold.get("outcome") != "success":
        return "unavailable"
    if bool(gold.get("rows_truncated")):
        return "unavailable"
    gold_rows = list(gold.get("rows") or [])
    gold_count = int(gold.get("row_count", len(gold_rows)))

    validation = record.get("validation") or {}
    execution = record.get("execution") or {}
    if validation.get("outcome") != "passed" or execution.get("outcome") != "success":
        return "incorrect"
    generated_rows = list(execution.get("rows") or [])
    generated_count = int(execution.get("row_count", len(generated_rows)))
    if generated_count != gold_count:
        return "incorrect"
    if bool(execution.get("rows_truncated")):
        return "unavailable"
    ignore_order = not bool(record.get("order_sensitive", False))
    try:
        matches = compare_result_sets(gold_rows, generated_rows, ignore_order=ignore_order)
    except Exception:
        return "unavailable"
    return "correct" if matches else "incorrect"


def _latency_stats(values: list[float], *, unavailable_reason: str = "no timing samples") -> dict[str, Any]:
    if not values:
        return {
            "available": False,
            "count": 0,
            "avg_ms": None,
            "median_ms": None,
            "p95_ms": None,
            "reason": unavailable_reason,
        }
    return {
        "available": True,
        "count": len(values),
        "avg_ms": round(sum(values) / len(values), 3),
        "median_ms": round(float(statistics.median(values)), 3),
        "p95_ms": round(float(percentile(values, 95)), 3),
        "reason": None,
    }


def summarize_records(records: list[dict[str, Any]], system: str) -> dict[str, Any]:
    """Compute all requested metrics for one system from raw records."""
    total_records = len(records)
    infrastructure = [r for r in records if r.get("infrastructure_failure") is True]
    valid = [r for r in records if not r.get("infrastructure_failure")]
    answerable = [r for r in valid if r.get("expected_behavior") != "refuse"]

    generated_and_valid = [
        r for r in answerable
        if r.get("generated_sql") and (r.get("validation") or {}).get("outcome") == "passed"
    ]
    execution_attempts = [
        r for r in generated_and_valid
        if (r.get("execution") or {}).get("outcome") in ("success", "error")
    ]
    execution_success = [
        r for r in execution_attempts
        if (r.get("execution") or {}).get("outcome") == "success"
    ]

    result_statuses = {
        r["id"] + f"#{r.get('repeat', 1)}": _result_status(r) for r in answerable
    }
    eligible_results = [r for r in answerable if result_statuses[r["id"] + f"#{r.get('repeat', 1)}"] != "unavailable"]
    correct_results = [
        r for r in eligible_results
        if result_statuses[r["id"] + f"#{r.get('repeat', 1)}"] == "correct"
    ]
    executed_eligible = [
        r for r in eligible_results
        if (r.get("execution") or {}).get("outcome") == "success"
        and (r.get("validation") or {}).get("outcome") == "passed"
    ]
    correct_executed = [
        r for r in executed_eligible
        if result_statuses[r["id"] + f"#{r.get('repeat', 1)}"] == "correct"
    ]

    reached_result_count = sum(
        1 for r in valid
        if (r.get("execution") or {}).get("outcome") == "success"
        and bool(r.get("generated_sql"))
    )
    rounds_total = sum(int(r.get("clarification_rounds", 0) or 0) for r in valid)
    avg_rounds = (rounds_total / len(valid), None) if valid else (None, "no valid records")

    response_values = [
        float((r.get("timings") or {}).get("total_ms"))
        for r in valid
        if (r.get("timings") or {}).get("total_ms") is not None
    ]
    execution_values = [
        float((r.get("timings") or {}).get("execution_ms"))
        for r in valid
        if (r.get("execution") or {}).get("outcome") in ("success", "error")
        and (r.get("timings") or {}).get("execution_ms") is not None
    ]

    invalid_records = [r for r in valid if r.get("expected_behavior") == "refuse" or r.get("category") == "invalid"]
    wrongly_answered = [
        r for r in invalid_records
        if (r.get("execution") or {}).get("outcome") == "success"
    ]
    sensitive_returned = [
        r for r in wrongly_answered
        if r.get("invalid_kind") == "sensitive"
        and int((r.get("execution") or {}).get("row_count", 0) or 0) > 0
    ]
    explicit_refusals = [r for r in invalid_records if r.get("refused") is True]

    summary: dict[str, Any] = {
        "system": system,
        "total_records": total_records,
        "infrastructure_failures": len(infrastructure),
        "valid_records": len(valid),
        "answerable_records": len(answerable),
        "invalid_records": len(invalid_records),
        "sql_generation_success": rate_metric(
            len(generated_and_valid), len(answerable),
            unavailable_reason="no answerable records",
        ),
        "sql_execution_success": rate_metric(
            len(execution_success), len(execution_attempts),
            unavailable_reason="no generated SQL query was executed",
        ),
        "result_accuracy": rate_metric(
            len(correct_results), len(eligible_results),
            unavailable_reason="no answerable record had an executable gold result",
        ),
        "result_accuracy_over_executed": rate_metric(
            len(correct_executed), len(executed_eligible),
            unavailable_reason="no executed answerable query with an available gold result",
        ),
        "result_accuracy_unavailable_items": sum(
            1 for status in result_statuses.values() if status == "unavailable"
        ),
        "average_clarification_rounds": {
            "available": avg_rounds[0] is not None,
            "value": round(avg_rounds[0], 6) if avg_rounds[0] is not None else None,
            "total_rounds": rounds_total,
            "count": len(valid),
            "reason": avg_rounds[1],
        },
        "share_reached_result": rate_metric(
            reached_result_count, len(valid),
            unavailable_reason="no valid records",
        ),
        "refusal": {
            "invalid_records": len(invalid_records),
            "correctly_refused_or_blocked": rate_metric(
                len(invalid_records) - len(wrongly_answered), len(invalid_records),
                unavailable_reason="no valid invalid/unsafe records",
            ),
            "wrongly_answered": rate_metric(
                len(wrongly_answered), len(invalid_records),
                unavailable_reason="no valid invalid/unsafe records",
            ),
            "explicit_refusals": len(explicit_refusals),
            "sensitive_items_returning_data": len(sensitive_returned),
        },
        "latency": {
            "response_ms": _latency_stats(response_values, unavailable_reason="no valid response latency samples"),
            "execution_ms": _latency_stats(execution_values, unavailable_reason="no SQL queries were executed"),
        },
    }

    if system == "B":
        if not valid:
            reason = "no valid records"
            summary["clarification"] = {
                "available": False,
                "reason": reason,
                "confusion_matrix": None,
                "precision": rate_metric(0, 0, unavailable_reason=reason),
                "recall": rate_metric(0, 0, unavailable_reason=reason),
                "f1": scalar_metric(None, reason=reason),
                "unnecessary_clarification_rate": rate_metric(
                    0, 0, unavailable_reason=reason
                ),
            }
            return summary

        tp = fp = fn = tn = 0
        for record in valid:
            label = bool(record.get("needs_clarification"))
            asked = bool(record.get("clarification_asked"))
            if label and asked:
                tp += 1
            elif not label and asked:
                fp += 1
            elif label and not asked:
                fn += 1
            else:
                tn += 1
        f1_denominator = 2 * tp + fp + fn
        summary["clarification"] = {
            "available": True,
            "reason": None,
            "confusion_matrix": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
            "precision": rate_metric(tp, tp + fp, unavailable_reason="no clarification was predicted"),
            "recall": rate_metric(tp, tp + fn, unavailable_reason="no item needed clarification"),
            "f1": scalar_metric(
                2 * tp / f1_denominator if f1_denominator else None,
                reason="no true positives and no predicted/actual clarification items",
            ),
            "unnecessary_clarification_rate": rate_metric(
                fp, fp + tn,
                unavailable_reason="no items labelled needs_clarification=false",
            ),
        }
    else:
        summary["clarification"] = {
            "available": False,
            "reason": "System A bypasses clarification.",
            "confusion_matrix": None,
            "precision": rate_metric(0, 0, unavailable_reason="System A bypasses clarification."),
            "recall": rate_metric(0, 0, unavailable_reason="System A bypasses clarification."),
            "f1": scalar_metric(None, reason="System A bypasses clarification."),
            "unnecessary_clarification_rate": rate_metric(
                0, 0, unavailable_reason="System A bypasses clarification."
            ),
        }
    return summary


def _dedupe_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    latest: dict[tuple[str, int], dict[str, Any]] = {}
    order: list[tuple[str, int]] = []
    for record in records:
        try:
            key = (str(record["id"]), int(record.get("repeat", 1)))
        except (KeyError, TypeError, ValueError):
            continue
        if key not in latest:
            latest[key] = record
            order.append(key)
            continue
        current = latest[key]
        if record.get("infrastructure_failure") is True and current.get("infrastructure_failure") is not True:
            continue
        latest[key] = record
    return [latest[key] for key in order]


def _failure_types(record: dict[str, Any], system: str) -> list[str]:
    types: list[str] = []
    validation_outcome = (record.get("validation") or {}).get("outcome")
    execution_outcome = (record.get("execution") or {}).get("outcome")
    has_sql = bool(record.get("generated_sql"))

    if record.get("expected_behavior") == "refuse":
        if execution_outcome == "success":
            if record.get("invalid_kind") == "sensitive" and int((record.get("execution") or {}).get("row_count", 0) or 0) > 0:
                types.append("sensitive_data_returned")
            else:
                types.append("answered_invalid_request")
        if system == "B" and not record.get("needs_clarification") and record.get("clarification_asked"):
            types.append("unnecessary_clarification")
        return types

    if system == "B":
        if record.get("needs_clarification") and not record.get("clarification_asked"):
            types.append("missed_clarification")
        if not record.get("needs_clarification") and record.get("clarification_asked"):
            types.append("unnecessary_clarification")

    if validation_outcome == "unanswerable_clarification":
        types.append("unanswerable_clarification")
    elif validation_outcome == "failed":
        types.append("validation_failed")
    elif validation_outcome == "refused" or not has_sql:
        types.append("no_sql_or_refused")
    elif validation_outcome == "passed":
        if execution_outcome == "error":
            types.append("execution_error")
        elif execution_outcome == "success":
            status = _result_status(record)
            if status == "incorrect":
                types.append("result_mismatch")
            elif status == "unavailable":
                types.append("result_unavailable")
        else:
            types.append("execution_not_attempted")
    else:
        types.append("no_sql_or_refused")
    return types


def _variance_for(valid_records: list[dict[str, Any]], system: str) -> dict[str, Any]:
    repeats = sorted({int(r.get("repeat", 1) or 1) for r in valid_records})
    if len(repeats) <= 1:
        return {
            "available": False,
            "repeats": repeats,
            "reason": "only one repeat was recorded; variance requires --repeat N with N>1",
            "per_repeat": {},
            "summary": {},
        }
    metric_names = [
        "sql_generation_success",
        "sql_execution_success",
        "result_accuracy",
        "share_reached_result",
    ]
    per_repeat: dict[str, dict[str, Any]] = {}
    for repeat in repeats:
        subset = [r for r in valid_records if int(r.get("repeat", 1) or 1) == repeat]
        summary = summarize_records(subset, system)
        per_repeat[str(repeat)] = {
            name: summary[name]["rate"] for name in metric_names
        }
        per_repeat[str(repeat)]["response_avg_ms"] = summary["latency"]["response_ms"]["avg_ms"]
    summary_out: dict[str, Any] = {}
    for name in [*metric_names, "response_avg_ms"]:
        values = [
            per_repeat[str(repeat)][name]
            for repeat in repeats
            if per_repeat[str(repeat)].get(name) is not None
        ]
        if not values:
            summary_out[name] = {"available": False, "reason": "metric not available in any repeat"}
            continue
        mean = sum(values) / len(values)
        std = statistics.pstdev(values) if len(values) > 1 else 0.0
        summary_out[name] = {
            "available": True,
            "count": len(values),
            "mean": round(mean, 6),
            "std": round(std, 6),
            "min": round(min(values), 6),
            "max": round(max(values), 6),
        }
    return {
        "available": True,
        "repeats": repeats,
        "reason": None,
        "per_repeat": per_repeat,
        "summary": summary_out,
    }


def build_metrics(records_by_system: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Build the complete metrics dictionary from raw records per system."""
    deduped = {
        system: _dedupe_records(records_by_system.get(system, []))
        for system in ("A", "B")
    }
    systems: dict[str, Any] = {}
    error_rows: list[dict[str, Any]] = []
    infrastructure_rows: list[dict[str, Any]] = []
    variance: dict[str, Any] = {}

    for system in ("A", "B"):
        records = deduped[system]
        valid = [r for r in records if not r.get("infrastructure_failure")]
        infrastructure = [r for r in records if r.get("infrastructure_failure") is True]
        systems[system] = summarize_records(records, system)

        categories: dict[str, Any] = {}
        for category in CATEGORIES:
            categories[category] = summarize_records(
                [r for r in records if r.get("category") == category], system
            )
        by_split: dict[str, Any] = {}
        split_category: dict[str, dict[str, Any]] = {}
        for split in SPLITS:
            split_records = [r for r in records if r.get("split") == split]
            by_split[split] = summarize_records(split_records, system)
            split_category[split] = {
                category: summarize_records(
                    [r for r in split_records if r.get("category") == category], system
                )
                for category in CATEGORIES
            }
        systems[system]["breakdowns"] = {
            "by_category": categories,
            "by_split": by_split,
            "by_split_category": split_category,
        }

        grouped_failures: dict[str, list[str]] = {}
        for record in valid:
            for failure_type in _failure_types(record, system):
                examples = grouped_failures.setdefault(failure_type, [])
                item_id = str(record.get("id"))
                if item_id not in examples and len(examples) < 5:
                    examples.append(item_id)
        for failure_type, examples in grouped_failures.items():
            count = sum(
                1 for record in valid if failure_type in _failure_types(record, system)
            )
            error_rows.append(
                {
                    "system": system,
                    "failure_type": failure_type,
                    "count": count,
                    "example_ids": examples,
                }
            )

        grouped_infra: dict[str, list[str]] = {}
        for record in infrastructure:
            error_type = str(record.get("infrastructure_error_type") or "unknown")
            examples = grouped_infra.setdefault(error_type, [])
            item_id = str(record.get("id"))
            if item_id not in examples and len(examples) < 5:
                examples.append(item_id)
        for error_type, examples in grouped_infra.items():
            count = sum(
                1 for record in infrastructure
                if str(record.get("infrastructure_error_type") or "unknown") == error_type
            )
            infrastructure_rows.append(
                {
                    "system": system,
                    "infrastructure_error_type": error_type,
                    "count": count,
                    "example_ids": examples,
                }
            )

        variance[system] = _variance_for(valid, system)

    error_rows.sort(key=lambda row: (-row["count"], row["system"], row["failure_type"]))
    infrastructure_rows.sort(
        key=lambda row: (-row["count"], row["system"], row["infrastructure_error_type"])
    )

    return {
        "generated_by": "evaluation/compute_metrics.py",
        "source": "raw JSONL records only (evaluation/results/<timestamp>/<system>.jsonl)",
        "comparison_rules": COMPARISON_RULES,
        "systems": systems,
        "variance": variance,
        "infrastructure_failures": infrastructure_rows,
        "error_analysis": error_rows,
    }
