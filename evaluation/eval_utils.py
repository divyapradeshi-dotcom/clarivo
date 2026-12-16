from __future__ import annotations

import hashlib
import json
import math
import re
import time
from collections.abc import Callable, Iterable
from decimal import Decimal
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel


FLOAT_TOLERANCE = 1e-6
T = TypeVar("T", bound=BaseModel)

_SECRET_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"sk-[A-Za-z0-9_\-]{10,}"),
)
_SYSTEM_FAILURE_CLASSES = frozenset(
    {
        "LLMResponseValidationError",
        "SQLValidationError",
        "SQLGenerationFailedError",
        "SQLExecutionValidationError",
        "SQLExecutionDatabaseError",
        "SQLExecutionTimeoutError",
        "SQLExecutionPermissionError",
        "EmptySQLQuestionError",
        "EmptyClarificationInputError",
    }
)
_SLOT_ALIASES = {
    "missing_metric": "metric",
    "multiple_columns": "metric",
    "ambiguous_term": "metric",
    "ambiguous_reference": "metric",
    "missing_time_period": "time_range",
    "time_period": "time_range",
    "time_range": "time_range",
    "date_range": "time_range",
    "year": "time_range",
    "missing_grouping": "grouping",
    "grouping": "grouping",
    "missing_filter": "filter",
    "filter": "filter",
    "filters": "filter",
    "unclear_ranking": "sorting",
    "sorting": "sorting",
    "limit": "limit",
}


def hash_key(model: str, system_prompt: str, user_prompt: str) -> str:
    payload = json.dumps(
        {"model": model, "system_prompt": system_prompt, "user_prompt": user_prompt},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def cache_get(cache_dir: Path, key: str) -> dict[str, Any] | None:
    path = cache_dir / f"{key}.json"
    if not path.exists():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def cache_put(cache_dir: Path, key: str, value: dict[str, Any]) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{key}.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )
    temporary.replace(path)


class DiskCachingProvider:
    """Wrap an LLM provider and cache structured responses by (model, prompt)."""

    def __init__(
        self,
        provider: Any,
        *,
        model: str,
        cache_dir: Path,
        cache_enabled: bool = True,
        delay_seconds: float = 0.0,
        sleep_func: Callable[[float], None] = time.sleep,
    ) -> None:
        self.provider = provider
        self.model = model
        self.cache_dir = Path(cache_dir)
        self.cache_enabled = bool(cache_enabled)
        self.delay_seconds = max(0.0, float(delay_seconds))
        self._sleep = sleep_func

    def generate_structured_output(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        config: Any = None,
    ) -> T:
        key = hash_key(self.model, system_prompt, user_prompt)
        if self.cache_enabled:
            cached = cache_get(self.cache_dir, key)
            if cached is not None:
                try:
                    return response_model.model_validate(cached)
                except Exception:
                    # A stale/incompatible cache entry is treated as a cache miss.
                    pass
        response = self.provider.generate_structured_output(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_model=response_model,
            config=config,
        )
        if self.delay_seconds > 0:
            self._sleep(self.delay_seconds)
        if self.cache_enabled:
            dumped = response.model_dump(mode="json")
            cache_put(self.cache_dir, key, dumped)
        return response


def normalize_value(value: Any) -> Any:
    """Convert a database value into a deterministic comparison representation."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (int, float)):
        numeric = float(value)
        if not math.isfinite(numeric):
            return str(numeric)
        return numeric
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    if isinstance(value, str):
        return value
    return str(value)


def _row_values(row: Any) -> tuple[Any, ...]:
    if isinstance(row, dict):
        return tuple(normalize_value(value) for value in row.values())
    if isinstance(row, (list, tuple)):
        return tuple(normalize_value(value) for value in row)
    raise TypeError("Result rows must be mappings or sequences.")


def _values_equal(left: Any, right: Any, float_tolerance: float) -> bool:
    if left is None or right is None:
        return left is None and right is None
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    if isinstance(left, float) and isinstance(right, float):
        if math.isfinite(left) and math.isfinite(right):
            return abs(left - right) <= float_tolerance
        return left == right
    return left == right


def _rows_equal(left: tuple[Any, ...], right: tuple[Any, ...], float_tolerance: float) -> bool:
    if len(left) != len(right):
        return False
    return all(
        _values_equal(a, b, float_tolerance)
        for a, b in zip(left, right, strict=True)
    )


def compare_result_sets(
    gold_rows: Iterable[Any],
    generated_rows: Iterable[Any],
    *,
    ignore_order: bool = True,
    float_tolerance: float = FLOAT_TOLERANCE,
) -> bool:
    """Compare two result sets using value tuples (column aliases are ignored).

    Rules:
    * Column aliases are ignored; values are compared by column position.
    * Numeric values (int/float/Decimal) are normalized to floats and compared
      with an absolute tolerance.
    * Duplicate rows are significant (multiset semantics).
    * When ``ignore_order`` is true, row order is ignored; otherwise row order
      must match exactly.
    """
    left = [_row_values(row) for row in gold_rows]
    right = [_row_values(row) for row in generated_rows]
    if len(left) != len(right):
        return False
    if not ignore_order:
        return all(
            _rows_equal(a, b, float_tolerance)
            for a, b in zip(left, right, strict=True)
        )

    used = [False] * len(right)
    for left_row in left:
        match_index = None
        for idx, right_row in enumerate(right):
            if used[idx]:
                continue
            if _rows_equal(left_row, right_row, float_tolerance):
                match_index = idx
                break
        if match_index is None:
            return False
        used[match_index] = True
    return True


def classify_infrastructure_error(exc: BaseException) -> str | None:
    """Classify transient/provider infrastructure failures; return None for system failures."""
    class_names = {cls.__name__ for cls in type(exc).__mro__}
    if class_names & _SYSTEM_FAILURE_CLASSES:
        return None
    text = f"{type(exc).__name__}: {exc}".lower()

    if "LLMRateLimitError" in class_names or any(
        needle in text
        for needle in (
            "rate limit",
            "rate_limit",
            "quota",
            "resource_exhausted",
            "resource exhausted",
            "429",
            "too many requests",
        )
    ):
        return "rate_limit"
    if "LLMTimeoutError" in class_names or any(
        needle in text
        for needle in ("timeout", "timed out", "deadline exceeded", "deadline")
    ):
        return "timeout"
    if "LLMNetworkError" in class_names or any(
        needle in text
        for needle in (
            "network",
            "connection",
            "connecterror",
            "unreachable",
            "dns",
            "502",
            "503",
            "504",
        )
    ):
        return "network"
    if (
        "LLMAuthenticationError" in class_names
        or "LLMConfigurationError" in class_names
        or any(
            needle in text
            for needle in (
                "authentication",
                "unauthorized",
                "invalid api key",
                "api key",
                "401",
                "403",
            )
        )
    ):
        return "auth"
    return None


def canonical_slot(name: str | None) -> str:
    cleaned = (name or "").strip().lower()
    return _SLOT_ALIASES.get(cleaned, cleaned)


def match_answer_for_question(question: Any, answers: dict[str, str]) -> str | None:
    """Match a simulated user answer to a clarification question by slot/id/category."""
    if not answers:
        return None
    if isinstance(question, dict):
        qid = question.get("id")
        category = question.get("category")
    else:
        qid = getattr(question, "id", None)
        category = getattr(question, "category", None)
    candidates = {
        str(qid or "").strip().lower(),
        str(category or "").strip().lower(),
        canonical_slot(str(qid or "")),
        canonical_slot(str(category or "")),
    }
    candidates.discard("")
    for key, value in answers.items():
        raw_key = str(key).strip().lower()
        if raw_key in candidates or canonical_slot(raw_key) in candidates:
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def percentile(values: list[float], pct: float) -> float | None:
    """Linear-interpolated percentile (pct in 0..100)."""
    if not values:
        return None
    ordered = sorted(float(value) for value in values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * (float(pct) / 100.0)
    lower = math.floor(rank)
    upper = math.ceil(rank)
    if lower == upper:
        return ordered[lower]
    weight = rank - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def wilson_interval(successes: int, total: int, z: float = 1.96) -> tuple[float, float] | None:
    if total <= 0:
        return None
    proportion_value = successes / total
    denominator = 1 + z * z / total
    center = (proportion_value + z * z / (2 * total)) / denominator
    margin = z * math.sqrt(
        (proportion_value * (1 - proportion_value) + z * z / (4 * total)) / total
    ) / denominator
    return max(0.0, center - margin), min(1.0, center + margin)


def proportion(count: int, total: int) -> float | None:
    return (count / total) if total else None


def redact_secrets(text: str | None, secrets: Iterable[str | None] = ()) -> str | None:
    if text is None:
        return None
    cleaned = str(text)
    for secret in secrets:
        if secret and len(secret) >= 4:
            cleaned = cleaned.replace(secret, "[REDACTED]")
    for pattern in _SECRET_PATTERNS:
        cleaned = pattern.sub("[REDACTED]", cleaned)
    return cleaned


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if not path.exists():
        return records
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict):
            records.append(record)
    return records


def completed_keys(path: Path) -> set[tuple[str, int]]:
    """Return (id, repeat) keys that already have a non-infrastructure record."""
    completed: set[tuple[str, int]] = set()
    for record in read_jsonl(path):
        if record.get("infrastructure_failure") is True:
            continue
        try:
            completed.add((str(record["id"]), int(record.get("repeat", 1))))
        except (KeyError, TypeError, ValueError):
            continue
    return completed


def load_latest_records(path: Path) -> list[dict[str, Any]]:
    """Load raw records, one per (id, repeat), preferring a non-infrastructure result."""
    latest: dict[tuple[str, int], dict[str, Any]] = {}
    order: list[tuple[str, int]] = []
    for record in read_jsonl(path):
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
