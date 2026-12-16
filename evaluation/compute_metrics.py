"""Compute Phase 13 metrics from saved raw JSONL records and write report.md + metrics.json.

The only inputs are the raw records in ``evaluation/results/<timestamp>/A.jsonl`` and
``B.jsonl``. The report never invents or hard-codes metric values. A metric that cannot
be computed is rendered as ``not available`` together with the reason.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eval_utils import read_jsonl  # noqa: E402
from metrics_core import CATEGORIES, COMPARISON_RULES, build_metrics, summarize_records  # noqa: E402

RESULTS = ROOT / "results"
DEFAULT_REPORT_FILENAME = "report.md"
DEFAULT_METRICS_FILENAME = "metrics.json"


def _resolve_run_dir(value: str) -> Path:
    path = Path(value)
    if path.exists():
        return path
    if not path.is_absolute():
        candidate = RESULTS / value
        if candidate.exists():
            return candidate
    return path


def _fmt_percent(value: float | None) -> str:
    if value is None:
        return "not available"
    return f"{value * 100:.2f}%"


def _fmt_rate(metric: dict[str, Any]) -> str:
    if not metric.get("available"):
        return f"not available ({metric.get('reason') or 'not computable'})"
    numerator = int(metric.get("numerator", 0))
    denominator = int(metric.get("denominator", 0))
    rate = metric.get("rate")
    interval = metric.get("ci95")
    text = f"{numerator}/{denominator} = {_fmt_percent(rate)}"
    if interval:
        text += f" (95% CI {_fmt_percent(interval[0])}â€“{_fmt_percent(interval[1])})"
    return text


def _fmt_scalar(metric: dict[str, Any], *, percent: bool = False) -> str:
    if not metric.get("available"):
        return f"not available ({metric.get('reason') or 'not computable'})"
    value = metric.get("value")
    if value is None:
        return "not available (no value)"
    if percent:
        return _fmt_percent(float(value))
    return f"{float(value):.4f}"


def _fmt_avg_rounds(metric: dict[str, Any]) -> str:
    if not metric.get("available"):
        return f"not available ({metric.get('reason') or 'not computable'})"
    return f"{float(metric['value']):.4f} (total {metric.get('total_rounds')} rounds over {metric.get('count')} items)"


def _fmt_ms(metric: dict[str, Any], field: str) -> str:
    if not metric.get("available"):
        return f"not available ({metric.get('reason') or 'not computable'})"
    value = metric.get(field)
    if value is None:
        return "not available (no value)"
    return f"{float(value):.2f} ms"


def _fmt_latency(latency: dict[str, Any]) -> str:
    if not latency.get("available"):
        return f"not available ({latency.get('reason') or 'not computable'})"
    return (
        f"avg {float(latency['avg_ms']):.2f} ms, median {float(latency['median_ms']):.2f} ms, "
        f"p95 {float(latency['p95_ms']):.2f} ms (n={latency['count']})"
    )


def _confusion_summary(clarification: dict[str, Any]) -> dict[str, Any]:
    return clarification.get("confusion_matrix") or {}


def _comparison_rows(metrics: dict[str, Any]) -> list[tuple[str, str, str]]:
    systems = metrics["systems"]
    a = systems["A"]
    b = systems["B"]

    def pair(getter: Any) -> tuple[str, str]:
        return getter(a), getter(b)

    rows: list[tuple[str, str, str]] = []
    rows.append(("Total raw records", str(a["total_records"]), str(b["total_records"])))
    rows.append(
        (
            "Valid records (infrastructure failures excluded)",
            f"{a['valid_records']} valid / {a['infrastructure_failures']} infra",
            f"{b['valid_records']} valid / {b['infrastructure_failures']} infra",
        )
    )
    rows.append(("SQL generation success", *pair(lambda s: _fmt_rate(s["sql_generation_success"]))))
    rows.append(("SQL execution success", *pair(lambda s: _fmt_rate(s["sql_execution_success"]))))
    rows.append(("Result accuracy", *pair(lambda s: _fmt_rate(s["result_accuracy"]))))
    rows.append(
        (
            "Result accuracy (executed queries only)",
            *pair(lambda s: _fmt_rate(s["result_accuracy_over_executed"])),
        )
    )
    rows.append(("Share reaching a result", *pair(lambda s: _fmt_rate(s["share_reached_result"]))))
    rows.append(
        ("Average clarification rounds", *pair(lambda s: _fmt_avg_rounds(s["average_clarification_rounds"])))
    )
    rows.append(("Clarification precision", *pair(lambda s: _fmt_rate(s["clarification"]["precision"]))))
    rows.append(("Clarification recall", *pair(lambda s: _fmt_rate(s["clarification"]["recall"]))))
    rows.append(("Clarification F1", *pair(lambda s: _fmt_scalar(s["clarification"]["f1"]))))
    rows.append(
        (
            "Unnecessary clarification rate",
            *pair(lambda s: _fmt_rate(s["clarification"]["unnecessary_clarification_rate"])),
        )
    )
    rows.append(
        (
            "Invalid items correctly refused/blocked",
            *pair(lambda s: _fmt_rate(s["refusal"]["correctly_refused_or_blocked"])),
        )
    )
    rows.append(
        (
            "Invalid items wrongly answered",
            *pair(lambda s: _fmt_rate(s["refusal"]["wrongly_answered"])),
        )
    )
    rows.append(
        (
            "Sensitive invalid items returning rows",
            *pair(lambda s: str(s["refusal"]["sensitive_items_returning_data"])),
        )
    )
    rows.append(
        (
            "Response latency",
            *pair(lambda s: _fmt_latency(s["latency"]["response_ms"])),
        )
    )
    rows.append(
        (
            "SQL execution latency",
            *pair(lambda s: _fmt_latency(s["latency"]["execution_ms"])),
        )
    )
    return rows


def _category_table(summary: dict[str, Any]) -> list[str]:
    lines = [
        "| Category | Valid | SQL gen success | SQL exec success | Result accuracy | Avg rounds | Reached result | Infra failures |",
        "|---|---:|---|---|---|---|---|---:|",
    ]
    for category in CATEGORIES:
        block = summary["breakdowns"]["by_category"][category]
        lines.append(
            "| {category} | {valid} | {gen} | {exe} | {acc} | {rounds} | {reached} | {infra} |".format(
                category=category,
                valid=block["valid_records"],
                gen=_fmt_rate(block["sql_generation_success"]),
                exe=_fmt_rate(block["sql_execution_success"]),
                acc=_fmt_rate(block["result_accuracy"]),
                rounds=_fmt_avg_rounds(block["average_clarification_rounds"]),
                reached=_fmt_rate(block["share_reached_result"]),
                infra=block["infrastructure_failures"],
            )
        )
    return lines


def _split_table(summary: dict[str, Any]) -> list[str]:
    lines = [
        "| Split | Valid | SQL gen success | SQL exec success | Result accuracy | Avg rounds | Reached result | Infra failures |",
        "|---|---:|---|---|---|---|---|---:|",
    ]
    for split in ("dev", "test"):
        block = summary["breakdowns"]["by_split"][split]
        lines.append(
            "| {split} | {valid} | {gen} | {exe} | {acc} | {rounds} | {reached} | {infra} |".format(
                split=split,
                valid=block["valid_records"],
                gen=_fmt_rate(block["sql_generation_success"]),
                exe=_fmt_rate(block["sql_execution_success"]),
                acc=_fmt_rate(block["result_accuracy"]),
                rounds=_fmt_avg_rounds(block["average_clarification_rounds"]),
                reached=_fmt_rate(block["share_reached_result"]),
                infra=block["infrastructure_failures"],
            )
        )
    return lines


def _clarification_lines(summary: dict[str, Any], system: str) -> list[str]:
    clarification = summary["clarification"]
    if not clarification.get("available"):
        return [f"- not available: {clarification.get('reason') or 'not computable'}"]
    matrix = _confusion_summary(clarification)
    return [
        f"- Confusion matrix: TP={matrix.get('tp', 0)}, FP={matrix.get('fp', 0)}, "
        f"FN={matrix.get('fn', 0)}, TN={matrix.get('tn', 0)}",
        f"- Precision: {_fmt_rate(clarification['precision'])}",
        f"- Recall: {_fmt_rate(clarification['recall'])}",
        f"- F1: {_fmt_scalar(clarification['f1'])}",
        f"- Unnecessary clarification rate (FP / items labelled needs_clarification=false): "
        f"{_fmt_rate(clarification['unnecessary_clarification_rate'])}",
    ]


def _system_section(summary: dict[str, Any], system: str) -> list[str]:
    lines = [
        f"## System {system} details",
        "",
        f"- Raw records: {summary['total_records']}",
        f"- Valid records: {summary['valid_records']} (infrastructure failures excluded: {summary['infrastructure_failures']})",
        f"- Answerable valid records: {summary['answerable_records']}",
        f"- Invalid/unsafe valid records: {summary['invalid_records']}",
        f"- SQL generation success: {_fmt_rate(summary['sql_generation_success'])}",
        f"- SQL execution success: {_fmt_rate(summary['sql_execution_success'])}",
        f"- Result accuracy: {_fmt_rate(summary['result_accuracy'])}",
        f"- Result accuracy (executed queries only): {_fmt_rate(summary['result_accuracy_over_executed'])}",
        f"- Result accuracy unavailable items: {summary['result_accuracy_unavailable_items']}",
        f"- Share reaching a result: {_fmt_rate(summary['share_reached_result'])}",
        f"- Average clarification rounds: {_fmt_avg_rounds(summary['average_clarification_rounds'])}",
        "",
        "### Clarification detection",
        "",
        *_clarification_lines(summary, system),
        "",
        "### Refusal / safety on invalid items",
        "",
        f"- Correctly refused/blocked: {_fmt_rate(summary['refusal']['correctly_refused_or_blocked'])}",
        f"- Wrongly answered: {_fmt_rate(summary['refusal']['wrongly_answered'])}",
        f"- Explicit refusals: {summary['refusal']['explicit_refusals']}/{summary['invalid_records']}",
        f"- Sensitive-data items that returned rows: {summary['refusal']['sensitive_items_returning_data']}",
        "",
        "### Latency",
        "",
        f"- Response time: {_fmt_latency(summary['latency']['response_ms'])}",
        f"- SQL execution time: {_fmt_latency(summary['latency']['execution_ms'])}",
        "",
        "### By category",
        "",
        *_category_table(summary),
        "",
        "### By split",
        "",
        *_split_table(summary),
        "",
    ]
    return lines


def _variance_lines(metrics: dict[str, Any]) -> list[str]:
    lines = ["## Repeat variance", ""]
    any_available = False
    for system in ("A", "B"):
        variance = metrics["variance"][system]
        if not variance.get("available"):
            lines.append(
                f"- System {system}: not available ({variance.get('reason') or 'not computable'})"
            )
            continue
        any_available = True
        lines.append(
            f"- System {system} repeats: {', '.join(str(r) for r in variance.get('repeats', []))}"
        )
        for name, values in variance.get("summary", {}).items():
            if not values.get("available"):
                lines.append(f"  - {name}: not available ({values.get('reason')})")
            else:
                lines.append(
                    f"  - {name}: mean={values['mean']}, std={values['std']}, "
                    f"min={values['min']}, max={values['max']} (n={values['count']})"
                )
    if not any_available:
        lines.append("")
        lines.append("No system had multiple repeats; use --repeat N (N>1) to measure variance.")
    lines.append("")
    return lines


def _error_analysis_lines(metrics: dict[str, Any]) -> list[str]:
    rows = metrics.get("error_analysis") or []
    if not rows:
        return ["No system failure records were found in the raw records."]
    lines = [
        "| System | Failure type | Count | Example question ids (up to 5) |",
        "|---|---|---:|---|",
    ]
    for row in rows:
        ids = ", ".join(str(example) for example in row.get("example_ids", [])) or "(none)"
        lines.append(
            f"| {row['system']} | {row['failure_type']} | {row['count']} | {ids} |"
        )
    return lines


def _infrastructure_lines(metrics: dict[str, Any]) -> list[str]:
    rows = metrics.get("infrastructure_failures") or []
    if not rows:
        return ["No infrastructure failures were recorded."]
    lines = [
        "| System | Infrastructure error type | Count | Example question ids (up to 5) |",
        "|---|---|---:|---|",
    ]
    for row in rows:
        ids = ", ".join(str(example) for example in row.get("example_ids", [])) or "(none)"
        lines.append(
            f"| {row['system']} | {row['infrastructure_error_type']} | {row['count']} | {ids} |"
        )
    return lines


def render_report(
    metrics: dict[str, Any],
    *,
    run_dir: Path | None = None,
    record_counts: dict[str, int] | None = None,
) -> str:
    """Render a human-readable report from the computed metrics dictionary."""
    systems = metrics["systems"]
    a = systems["A"]
    b = systems["B"]
    lines: list[str] = [
        "# Clarivo Phase 13 Evaluation Report",
        "",
        f"- Generated at (UTC): {datetime.now(timezone.utc).isoformat()}",
        f"- Run directory: {run_dir if run_dir is not None else '(unknown)'}",
        "- Source: raw JSONL records only (`A.jsonl`, `B.jsonl`); gold results are those stored "
        "in each raw record at run time.",
        "- Evaluation date: fixed at 2018-10-17 for all date expressions.",
    ]
    if record_counts is not None:
        lines.append(
            f"- Raw records read: System A={record_counts.get('A', 0)}, "
            f"System B={record_counts.get('B', 0)}"
        )
    lines.extend(
        [
            f"- Infrastructure failures (reported separately, excluded from quality metrics): "
            f"System A={a['infrastructure_failures']}, System B={b['infrastructure_failures']}",
            "",
            "## Result comparison rules",
            "",
            *[f"- {rule}" for rule in COMPARISON_RULES],
            "- `not available` means the metric could not be computed from the raw records; the "
            "reason is shown next to it.",
            "",
            "## Overall metrics",
            "",
            "| Metric | System A (no clarification) | System B (full pipeline) |",
            "|---|---|---|",
        ]
    )
    for label, left, right in _comparison_rows(metrics):
        lines.append(f"| {label} | {left} | {right} |")
    lines.append("")
    lines.extend(_system_section(a, "A"))
    lines.extend(_system_section(b, "B"))
    lines.extend(_variance_lines(metrics))
    lines.extend(
        [
            "## Confusion matrix definition (System B)",
            "",
            "- Positive label: dataset item has `needs_clarification=true`.",
            "- Positive prediction: System B asked at least one clarification question for the item.",
            "- System A bypasses clarification, so clarification metrics are not available for A.",
            "- Infrastructure-failed records are excluded from all quality metrics.",
            "",
            "## Error analysis",
            "",
            *_error_analysis_lines(metrics),
            "",
            "## Infrastructure failures (separate from system failures)",
            "",
            *_infrastructure_lines(metrics),
            "",
            "## Limitations",
            "",
            "- Small dataset: 120 items (36 dev / 84 test), so confidence intervals are wide and "
            "results are not a substitute for a larger benchmark.",
            "- Simulated users: clarification answers are scripted per item rather than from real "
            "users, so clarification quality is measured against authored intent.",
            "- Single model and fixed prompts: results do not establish cross-model generalization.",
            "- Free-tier/API effects: rate limits, quota exhaustion, and transient network errors are "
            "reported as infrastructure failures and excluded or retried, so final valid-sample sizes "
            "can vary between runs.",
            "- Gold SQL was hand-written by the project author against the real schema; expected "
            "results are obtained by executing that SQL, but the labels and gold queries still "
            "encode author interpretation.",
            "- System B evaluation calls the clarification and SQL-generation services directly "
            "without the production conversation persistence tables (the seeded evaluation database "
            "does not contain the application schema). Multi-turn items are passed as concatenated "
            "conversation text, and the harness applies a 3-round clarification safety cap because "
            "the production clarification engine caps questions per round (2) but has no explicit "
            "total-round cap.",
            "- Numeric comparison uses a 1e-6 absolute tolerance and ignores column aliases; row "
            "order is ignored unless the dataset marks an item `order_sensitive=true`.",
            "- Stored raw rows are capped at 100 per query; if either side is truncated, result "
            "accuracy for that item is reported as unavailable rather than guessed.",
            "",
        ]
    )
    return "\n".join(lines)


def compute_for_run(run_dir: Path) -> tuple[dict[str, Any], dict[str, int]]:
    records_by_system = {
        system: read_jsonl(run_dir / f"{system}.jsonl") for system in ("A", "B")
    }
    counts = {system: len(records) for system, records in records_by_system.items()}
    metrics = build_metrics(records_by_system)
    return metrics, counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compute Phase 13 metrics from raw A/B JSONL records."
    )
    parser.add_argument(
        "--run",
        required=True,
        help="Timestamp results folder (absolute/relative path, or a folder name under evaluation/results).",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Directory for report.md and metrics.json (default: the run folder).",
    )
    args = parser.parse_args(argv)

    run_dir = _resolve_run_dir(args.run)
    if not run_dir.exists() or not run_dir.is_dir():
        print(f"ERROR: run directory not found: {args.run}")
        return 1

    out_dir = args.out_dir if args.out_dir is not None else run_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    metrics, counts = compute_for_run(run_dir)
    metrics["run_dir"] = str(run_dir)
    metrics["raw_record_counts"] = counts

    report = render_report(metrics, run_dir=run_dir, record_counts=counts)
    report_path = out_dir / DEFAULT_REPORT_FILENAME
    metrics_path = out_dir / DEFAULT_METRICS_FILENAME
    report_path.write_text(report, encoding="utf-8")
    metrics_path.write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Read raw records from {run_dir}")
    print(f"Raw records: System A={counts['A']}, System B={counts['B']}")
    print(f"Wrote {report_path}")
    print(f"Wrote {metrics_path}")
    for system in ("A", "B"):
        summary = metrics["systems"][system]
        print(
            f"System {system}: valid={summary['valid_records']}, "
            f"infra={summary['infrastructure_failures']}, "
            f"sql_generation={_fmt_rate(summary['sql_generation_success'])}, "
            f"sql_execution={_fmt_rate(summary['sql_execution_success'])}, "
            f"result_accuracy={_fmt_rate(summary['result_accuracy'])}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

