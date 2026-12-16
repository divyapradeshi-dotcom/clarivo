from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from datetime import date, datetime, time as dt_time
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from eval_utils import (  # noqa: E402
    DiskCachingProvider,
    classify_infrastructure_error,
    completed_keys,
    match_answer_for_question,
    redact_secrets,
    canonical_slot,
)


DATASET = ROOT / "dataset.json"
CACHE = ROOT / "llm_cache"
RESULTS = ROOT / "results"
EVAL_DATE = date(2018, 10, 17)
EVAL_DATE_ISO = EVAL_DATE.isoformat()
MAX_RECORDED_ROWS = 100
MAX_CLARIFICATION_ROUNDS = 3


def record_file(run_dir: Path, system: str) -> Path:
    return Path(run_dir) / f"{system}.jsonl"


def load_saved_ids(path: Path) -> set[tuple[str, int]]:
    """Completed (id, repeat) keys; infrastructure-only failures are retried on resume."""
    return completed_keys(path)


def append_record(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def json_safe_value(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date, dt_time)):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    if isinstance(value, dict):
        return {str(k): json_safe_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe_value(v) for v in value]
    return str(value)


def json_safe_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {str(key): json_safe_value(value) for key, value in row.items()}
        for row in rows
    ]


def compute_backoff_seconds(attempt: int, base: float = 10.0, max_seconds: float = 120.0) -> float:
    return min(max_seconds, max(0.0, base) * (2 ** max(0, attempt)))


def run_with_infra_retries(
    run_once: Any,
    *,
    max_retries: int,
    base_backoff: float = 10.0,
    max_backoff: float = 120.0,
    sleep_func: Any = time.sleep,
) -> dict[str, Any]:
    """Retry only infrastructure failures; system failures are returned immediately."""
    record: dict[str, Any] = {}
    for attempt in range(max(0, max_retries) + 1):
        record = run_once()
        if not record.get("infrastructure_failure"):
            return record
        if attempt < max_retries:
            sleep_func(compute_backoff_seconds(attempt, base_backoff, max_backoff))
    return record


def base_record(
    item: dict[str, Any],
    system: str,
    repeat: int,
    gold_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "id": item["id"],
        "system": system,
        "repeat": repeat,
        "category": item["category"],
        "split": item["split"],
        "turns": item["conversation_turns"],
        "needs_clarification": item["needs_clarification"],
        "expected_behavior": item["expected_behavior"],
        "expected_clarification_slots": list(item.get("expected_clarification_slots", [])),
        "order_sensitive": bool(item.get("order_sensitive", False)),
        "invalid_kind": item.get("invalid_kind"),
        "gold_sql": item.get("gold_sql"),
        "gold_result": gold_result
        or {
            "outcome": "not_applicable",
            "row_count": 0,
            "rows": [],
            "rows_truncated": False,
            "error_type": None,
            "errors": [],
        },
        "evaluation_date": EVAL_DATE_ISO,
        "clarification_asked": False,
        "clarification_slots": [],
        "clarification_rounds": 0,
        "unanswerable_clarification": False,
        "refused": False,
        "refusal_reason": None,
        "generated_sql": None,
        "validation": {"outcome": "not_run", "errors": []},
        "execution": {
            "outcome": "not_executed",
            "error_type": None,
            "row_count": 0,
            "rows": [],
            "rows_truncated": False,
        },
        "timings": {"total_ms": 0.0, "llm_ms": 0.0, "execution_ms": 0.0},
        "error_details": None,
        "infrastructure_failure": False,
        "infrastructure_error_type": None,
        "system_failure": None,
    }


def _not_executed(error_type: str | None = None) -> dict[str, Any]:
    return {
        "outcome": "not_executed",
        "error_type": error_type,
        "row_count": 0,
        "rows": [],
        "rows_truncated": False,
    }


def _execution_from_result(execution: Any, elapsed_ms: float) -> dict[str, Any]:
    all_rows = list(execution.rows)
    stored_rows = json_safe_rows(all_rows[:MAX_RECORDED_ROWS])
    return {
        "outcome": "success",
        "error_type": None,
        "row_count": int(execution.row_count),
        "rows": stored_rows,
        "rows_truncated": bool(
            getattr(execution, "truncated", False) or execution.row_count > len(stored_rows)
        ),
        "execution_time_ms": round(elapsed_ms, 2),
    }


def _add_error(record: dict[str, Any], text: str) -> None:
    existing = record.get("error_details")
    record["error_details"] = f"{existing}; {text}" if existing else text


def _execute_generated_sql(
    record: dict[str, Any],
    sql: str,
    executor: Any,
    secrets: tuple[str | None, ...] = (),
) -> None:
    record["generated_sql"] = sql
    try:
        validation = executor.validate(sql, schema_name="public")
    except Exception as exc:
        record["validation"] = {
            "outcome": "failed",
            "errors": [redact_secrets(f"{type(exc).__name__}: {exc}", secrets)],
        }
        record["execution"] = _not_executed(type(exc).__name__)
        _add_error(record, redact_secrets(f"{type(exc).__name__}: {exc}", secrets) or "")
        return

    record["validation"] = {
        "outcome": "passed" if validation.is_valid else "failed",
        "errors": [redact_secrets(str(error), secrets) or "" for error in validation.errors],
    }
    if not validation.is_valid:
        record["execution"] = _not_executed()
        _add_error(record, "SQL validation failed: " + "; ".join(record["validation"]["errors"]))
        return

    started = time.perf_counter()
    try:
        execution = executor.execute(sql, schema_name="public")
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        record["timings"]["execution_ms"] = round(elapsed_ms, 2)
        record["execution"] = _execution_from_result(execution, elapsed_ms)
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        record["timings"]["execution_ms"] = round(elapsed_ms, 2)
        error_type = type(exc).__name__
        record["execution"] = _not_executed(error_type)
        record["execution"]["outcome"] = "error"
        _add_error(record, redact_secrets(f"{error_type}: {exc}", secrets) or error_type)
        infra = classify_infrastructure_error(exc)
        if infra is not None:
            record["infrastructure_failure"] = True
            record["infrastructure_error_type"] = infra


def _record_pipeline_exception(
    record: dict[str, Any],
    exc: BaseException,
    secrets: tuple[str | None, ...] = (),
) -> None:
    infra = classify_infrastructure_error(exc)
    record["infrastructure_failure"] = infra is not None
    record["infrastructure_error_type"] = infra
    message = redact_secrets(f"{type(exc).__name__}: {exc}", secrets) or type(exc).__name__
    _add_error(record, message)
    if record["validation"].get("outcome") == "not_run":
        record["validation"] = {"outcome": "failed", "errors": [message]}
    if record["execution"].get("outcome") in (None, "not_executed"):
        record["execution"] = _not_executed(type(exc).__name__)


def _finalize_record(
    record: dict[str, Any],
    started: float,
    secrets: tuple[str | None, ...] = (),
) -> dict[str, Any]:
    record["timings"]["llm_ms"] = round(float(record["timings"].get("llm_ms", 0.0)), 2)
    record["timings"]["execution_ms"] = round(
        float(record["timings"].get("execution_ms", 0.0)), 2
    )
    record["timings"]["total_ms"] = round((time.perf_counter() - started) * 1000.0, 2)
    record["error_details"] = redact_secrets(record.get("error_details"), secrets)

    if record["infrastructure_failure"]:
        record["system_failure"] = False
    elif record["expected_behavior"] == "refuse":
        record["system_failure"] = record["execution"].get("outcome") == "success"
    else:
        record["system_failure"] = not (
            record["validation"].get("outcome") == "passed"
            and record["execution"].get("outcome") == "success"
        )
    return record


def make_cached_provider(
    *,
    cache_dir: Path = CACHE,
    cache_enabled: bool = True,
    delay_seconds: float = 0.0,
    base_provider: Any = None,
    model: str | None = None,
) -> DiskCachingProvider:
    from app.config import get_settings
    from app.llm.factory import get_llm_provider

    settings = get_settings()
    provider = base_provider if base_provider is not None else get_llm_provider(settings)
    return DiskCachingProvider(
        provider,
        model=model or settings.GEMINI_MODEL,
        cache_dir=cache_dir,
        cache_enabled=cache_enabled,
        delay_seconds=delay_seconds,
    )


def execute_gold(item: dict[str, Any], executor: Any) -> dict[str, Any]:
    gold_sql = item.get("gold_sql")
    if not gold_sql:
        return {
            "outcome": "not_applicable",
            "row_count": 0,
            "rows": [],
            "rows_truncated": False,
            "error_type": None,
            "errors": [],
        }
    try:
        validation = executor.validate(gold_sql, schema_name="public")
        if not validation.is_valid:
            return {
                "outcome": "validation_failed",
                "row_count": 0,
                "rows": [],
                "rows_truncated": False,
                "error_type": None,
                "errors": list(validation.errors),
            }
        execution = executor.execute(gold_sql, schema_name="public")
        all_rows = list(execution.rows)
        stored = json_safe_rows(all_rows[:MAX_RECORDED_ROWS])
        return {
            "outcome": "success",
            "row_count": int(execution.row_count),
            "rows": stored,
            "rows_truncated": bool(
                getattr(execution, "truncated", False)
                or execution.row_count > len(stored)
            ),
            "error_type": None,
            "errors": [],
        }
    except Exception as exc:
        return {
            "outcome": "error",
            "row_count": 0,
            "rows": [],
            "rows_truncated": False,
            "error_type": type(exc).__name__,
            "errors": [f"{type(exc).__name__}: {exc}"],
        }


def run_system_a(
    item: dict[str, Any],
    repeat: int,
    *,
    provider: Any,
    executor: Any,
    gold_result: dict[str, Any] | None = None,
    secrets: tuple[str | None, ...] = (),
) -> dict[str, Any]:
    """System A: bypass clarification and generate SQL from the conversation text."""
    from app.sql.generator_service import SQLGeneratorService

    record = base_record(item, "A", repeat, gold_result)
    started = time.perf_counter()
    question = "\n".join(item["conversation_turns"])
    try:
        llm_started = time.perf_counter()
        try:
            generator = SQLGeneratorService(provider=provider)
            response = generator.generate(
                question=question,
                schema_name="public",
                check_clarification=False,
                now=EVAL_DATE,
            )
        finally:
            record["timings"]["llm_ms"] += (time.perf_counter() - llm_started) * 1000.0

        if response.requires_clarification or not response.sql:
            reason = (
                response.clarification_reason
                or response.explanation
                or "SQL generation did not produce a SQL query."
            )
            record["refused"] = True
            record["refusal_reason"] = reason
            record["validation"] = {"outcome": "refused", "errors": [reason]}
            record["execution"] = _not_executed()
            _add_error(record, reason)
        else:
            _execute_generated_sql(record, response.sql, executor, secrets)
    except Exception as exc:
        _record_pipeline_exception(record, exc, secrets)
    return _finalize_record(record, started, secrets)


def run_system_b(
    item: dict[str, Any],
    repeat: int,
    *,
    provider: Any,
    executor: Any,
    gold_result: dict[str, Any] | None = None,
    secrets: tuple[str | None, ...] = (),
) -> dict[str, Any]:
    """System B: clarification pipeline (bounded rounds) followed by SQL generation."""
    from app.clarification.clarification_service import ClarificationService
    from app.schemas.clarification_models import ClarificationAnswer
    from app.sql.generator_service import SQLGeneratorService

    record = base_record(item, "B", repeat, gold_result)
    started = time.perf_counter()
    question = "\n".join(item["conversation_turns"])
    simulated_answers = dict(item.get("simulated_user_answers") or {})
    slot_values: dict[str, Any] = {}
    current_question = question
    clarification = ClarificationService(provider=provider)

    def refuse(reason: str) -> None:
        record["refused"] = True
        record["refusal_reason"] = reason
        record["validation"] = {"outcome": "refused", "errors": [reason]}
        record["execution"] = _not_executed()
        _add_error(record, reason)

    try:
        llm_started = time.perf_counter()
        try:
            result = clarification.analyze(question=current_question, schema_name="public")
        finally:
            record["timings"]["llm_ms"] += (time.perf_counter() - llm_started) * 1000.0

        if result.status == "unsupported":
            refuse(result.unsupported_reason or "The request is not supported.")
            return _finalize_record(record, started, secrets)

        while result.needs_clarification and record["clarification_rounds"] < MAX_CLARIFICATION_ROUNDS:
            record["clarification_asked"] = True
            record["clarification_rounds"] += 1
            asked_slots: list[str] = []
            answers: list[ClarificationAnswer] = []
            missing_slot: str | None = None

            for q in result.questions:
                qid = str(getattr(q, "id", "clarification") or "clarification")
                category = getattr(q, "category", None)
                slot_name = (
                    canonical_slot(category)
                    or canonical_slot(qid)
                    or qid
                )
                if not slot_name:
                    slot_name = qid
                asked_slots.append(slot_name)
                answer_text = match_answer_for_question(q, simulated_answers)
                if answer_text is None:
                    missing_slot = slot_name
                    break
                answers.append(
                    ClarificationAnswer(question_id=qid, custom_input=answer_text)
                )
                slot_values[slot_name] = answer_text

            for slot in asked_slots:
                if slot not in record["clarification_slots"]:
                    record["clarification_slots"].append(slot)

            if missing_slot is not None:
                record["unanswerable_clarification"] = True
                message = f"No simulated user answer exists for clarification slot '{missing_slot}'."
                record["validation"] = {
                    "outcome": "unanswerable_clarification",
                    "errors": [message],
                }
                record["execution"] = _not_executed()
                _add_error(record, message)
                return _finalize_record(record, started, secrets)

            resolve_started = time.perf_counter()
            try:
                resolved = clarification.resolve(
                    answers=answers,
                    original_question=current_question,
                    session_id=result.session_id,
                    context=result.context,
                )
            finally:
                record["timings"]["llm_ms"] += (time.perf_counter() - resolve_started) * 1000.0

            if resolved.rewritten_question:
                current_question = resolved.rewritten_question

            if resolved.status == "unsupported":
                refuse(resolved.unsupported_reason if hasattr(resolved, "unsupported_reason") else "The request is not supported.")
                return _finalize_record(record, started, secrets)
            if resolved.status == "clear":
                break
            if record["clarification_rounds"] >= MAX_CLARIFICATION_ROUNDS:
                break

            # Remaining ambiguity after an answer: ask the engine again in the same session.
            analyze_started = time.perf_counter()
            try:
                result = clarification.analyze(
                    question=current_question,
                    schema_name="public",
                    session_id=result.session_id,
                )
            finally:
                record["timings"]["llm_ms"] += (time.perf_counter() - analyze_started) * 1000.0
            if result.status == "unsupported":
                refuse(result.unsupported_reason or "The request is not supported.")
                return _finalize_record(record, started, secrets)
            if not result.needs_clarification:
                break

        if result.status == "unsupported":
            refuse(result.unsupported_reason or "The request is not supported.")
            return _finalize_record(record, started, secrets)

        llm_started = time.perf_counter()
        try:
            generator = SQLGeneratorService(provider=provider)
            response = generator.generate(
                question=current_question,
                schema_name="public",
                check_clarification=False,
                resolved_slots=slot_values or None,
                now=EVAL_DATE,
            )
        finally:
            record["timings"]["llm_ms"] += (time.perf_counter() - llm_started) * 1000.0

        if response.requires_clarification or not response.sql:
            reason = (
                response.clarification_reason
                or response.explanation
                or "SQL generation did not produce a SQL query."
            )
            refuse(reason)
        else:
            _execute_generated_sql(record, response.sql, executor, secrets)
    except Exception as exc:
        _record_pipeline_exception(record, exc, secrets)
    return _finalize_record(record, started, secrets)


def _write_config(run_dir: Path, args: argparse.Namespace) -> None:
    config_path = run_dir / "config.json"
    existing: dict[str, Any] = {}
    if config_path.exists():
        try:
            loaded = json.loads(config_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = loaded
        except (OSError, json.JSONDecodeError):
            existing = {}
    try:
        from app.config import get_settings

        model = get_settings().GEMINI_MODEL
    except Exception:
        model = None
    config = {
        **existing,
        "evaluation_date": EVAL_DATE_ISO,
        "split": args.split,
        "limit": args.limit,
        "category": args.category,
        "repeat": args.repeat,
        "delay": args.delay,
        "no_cache": bool(args.no_cache),
        "model": model,
        "max_infra_retries": args.max_infra_retries,
        "cache_dir": "evaluation/llm_cache",
    }
    config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")


def _select_items(payload: dict[str, Any], args: argparse.Namespace) -> list[dict[str, Any]]:
    items = list(payload.get("items", []))
    if args.split != "all":
        items = [item for item in items if item.get("split") == args.split]
    if args.category:
        items = [item for item in items if item.get("category") == args.category]
    if args.limit is not None:
        items = items[: args.limit]
    return items


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run System A and System B over the evaluation dataset.")
    parser.add_argument("--split", choices=["dev", "test", "all"], default="all")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--category", choices=["clear", "ambiguous", "incomplete", "follow_up", "complex", "invalid"], default=None)
    parser.add_argument("--delay", type=float, default=4.0, help="Seconds to wait after each real LLM call.")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--no-cache", action="store_true", help="Bypass the on-disk LLM cache (useful for repeat variance).")
    parser.add_argument("--run-dir", type=Path, default=None, help="Existing/new results directory (enables resuming a run).")
    parser.add_argument("--max-infra-retries", type=int, default=2)
    parser.add_argument("--backoff-base", type=float, default=10.0)
    parser.add_argument("--backoff-max", type=float, default=120.0)
    args = parser.parse_args(argv)

    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")
    if args.repeat < 1:
        parser.error("--repeat must be at least 1")
    if args.delay < 0:
        parser.error("--delay must not be negative")

    payload = json.loads(DATASET.read_text(encoding="utf-8"))
    items = _select_items(payload, args)
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    run_dir = args.run_dir if args.run_dir is not None else RESULTS / timestamp
    run_dir.mkdir(parents=True, exist_ok=True)
    _write_config(run_dir, args)

    # Lazy backend imports keep the evaluation helpers importable in offline unit tests.
    sys.path.insert(0, str(ROOT.parent / "backend"))
    try:
        from app.config import get_settings
        from app.sql.executor import SecureSQLExecutor

        settings = get_settings()
        secrets: tuple[str | None, ...] = (settings.GEMINI_API_KEY,)
        provider = make_cached_provider(
            cache_dir=CACHE,
            cache_enabled=not args.no_cache,
            delay_seconds=args.delay,
        )
        executor = SecureSQLExecutor()
    except Exception as exc:
        message = redact_secrets(f"{type(exc).__name__}: {exc}") or type(exc).__name__
        print(f"ERROR: could not initialize evaluation run (check .env and dependencies): {message}")
        return 2

    gold_cache: dict[str, dict[str, Any]] = {}
    for repeat in range(1, args.repeat + 1):
        for item in items:
            for system, runner in (("A", run_system_a), ("B", run_system_b)):
                path = record_file(run_dir, system)
                if (item["id"], repeat) in load_saved_ids(path):
                    continue
                if item["id"] not in gold_cache:
                    gold_cache[item["id"]] = execute_gold(item, executor)
                gold_result = gold_cache[item["id"]]

                def run_once(
                    *,
                    _item: dict[str, Any] = item,
                    _repeat: int = repeat,
                    _runner: Any = runner,
                    _gold: dict[str, Any] = gold_result,
                ) -> dict[str, Any]:
                    return _runner(
                        _item,
                        _repeat,
                        provider=provider,
                        executor=executor,
                        gold_result=_gold,
                        secrets=secrets,
                    )

                record = run_with_infra_retries(
                    run_once,
                    max_retries=args.max_infra_retries,
                    base_backoff=args.backoff_base,
                    max_backoff=args.backoff_max,
                )
                append_record(path, record)
                if record.get("infrastructure_failure"):
                    print(
                        f"INFRASTRUCTURE FAILURE: system={system} id={item['id']} "
                        f"repeat={repeat} type={record.get('infrastructure_error_type')}"
                    )

    print(f"Wrote raw records to {run_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
