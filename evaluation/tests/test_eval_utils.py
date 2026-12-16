from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import BaseModel

from eval_utils import (
    DiskCachingProvider,
    cache_get,
    classify_infrastructure_error,
    compare_result_sets,
    completed_keys,
    hash_key,
    load_latest_records,
    match_answer_for_question,
    percentile,
    redact_secrets,
    wilson_interval,
)


class _Out(BaseModel):
    value: str


class _FakeProvider:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def generate_structured_output(
        self, *, system_prompt: str, user_prompt: str, response_model: type, config=None
    ):
        self.calls.append(
            {
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
                "response_model": response_model,
            }
        )
        return response_model(value=f"answer-{len(self.calls)}")


# ---------------------------------------------------------------------------
# Result-set comparison
# ---------------------------------------------------------------------------


def test_compare_ignores_column_aliases_and_default_row_order() -> None:
    gold = [{"total": 10}, {"total": 20}]
    generated = [{"alias_b": 20}, {"alias_a": 10}]
    assert compare_result_sets(gold, generated) is True


def test_compare_is_order_sensitive_when_requested() -> None:
    gold = [{"v": 1}, {"v": 2}]
    generated = [{"v": 2}, {"v": 1}]
    assert compare_result_sets(gold, generated) is True
    assert compare_result_sets(gold, generated, ignore_order=False) is False
    assert compare_result_sets(gold, [{"v": 1}, {"v": 2}], ignore_order=False) is True


def test_compare_normalizes_numbers_and_applies_float_tolerance() -> None:
    gold = [{"v": Decimal("0.3"), "n": 2}]
    generated = [{"v": 0.1 + 0.2, "n": 2.0}]
    assert compare_result_sets(gold, generated) is True
    assert compare_result_sets(gold, [{"v": 0.30001, "n": 2}]) is False
    assert compare_result_sets(
        gold, [{"v": 0.3000005, "n": 2}], float_tolerance=1e-6
    ) is True


def test_compare_checks_duplicates_and_row_count() -> None:
    assert compare_result_sets([[1], [1], [2]], [[2], [1], [1]]) is True
    assert compare_result_sets([[1], [1]], [[1], [2]]) is False
    assert compare_result_sets([[1]], [[1], [1]]) is False
    assert compare_result_sets([[1], [1]], [[1]]) is False


def test_compare_column_count_null_and_boolean_semantics() -> None:
    assert compare_result_sets([[1, "a"]], [[1]]) is False
    assert compare_result_sets([[None]], [[None]]) is True
    assert compare_result_sets([[None]], [[0]]) is False
    assert compare_result_sets([[True]], [[1]]) is False
    assert compare_result_sets([["x"]], [["x"]]) is True


# ---------------------------------------------------------------------------
# Disk cache
# ---------------------------------------------------------------------------


def test_disk_cache_hits_by_model_and_prompt_and_survives_new_wrapper(tmp_path: Path) -> None:
    provider = _FakeProvider()
    sleeps: list[float] = []
    cache_dir = tmp_path / "cache"
    wrapper = DiskCachingProvider(
        provider,
        model="model-x",
        cache_dir=cache_dir,
        delay_seconds=2.0,
        sleep_func=sleeps.append,
    )

    first = wrapper.generate_structured_output(
        system_prompt="sys", user_prompt="hello", response_model=_Out
    )
    second = wrapper.generate_structured_output(
        system_prompt="sys", user_prompt="hello", response_model=_Out
    )
    third = wrapper.generate_structured_output(
        system_prompt="sys", user_prompt="different", response_model=_Out
    )

    assert first.value == "answer-1"
    assert second.value == "answer-1"
    assert third.value == "answer-2"
    assert len(provider.calls) == 2
    assert sleeps == [2.0, 2.0]  # cached hit does not sleep; each real call does

    key = hash_key("model-x", "sys", "hello")
    cached = cache_get(cache_dir, key)
    assert cached is not None
    assert cached["value"] == "answer-1"

    # A fresh wrapper pointing at the same cache directory is a cache hit.
    new_wrapper = DiskCachingProvider(
        _FakeProvider(), model="model-x", cache_dir=cache_dir, sleep_func=lambda _: None
    )
    again = new_wrapper.generate_structured_output(
        system_prompt="sys", user_prompt="hello", response_model=_Out
    )
    assert again.value == "answer-1"


def test_disk_cache_key_changes_with_model_and_corrupt_entries_are_cache_misses(
    tmp_path: Path,
) -> None:
    provider = _FakeProvider()
    wrapper = DiskCachingProvider(provider, model="m1", cache_dir=tmp_path)
    wrapper.generate_structured_output(system_prompt="s", user_prompt="u", response_model=_Out)
    other_model = DiskCachingProvider(provider, model="m2", cache_dir=tmp_path)
    other_model.generate_structured_output(system_prompt="s", user_prompt="u", response_model=_Out)
    assert len(provider.calls) == 2
    assert hash_key("m1", "s", "u") != hash_key("m2", "s", "u")

    # Corrupt cache file should not crash and should trigger a fresh provider call.
    corrupt_dir = tmp_path / "corrupt"
    corrupt_dir.mkdir()
    key = hash_key("m1", "s", "u")
    (corrupt_dir / f"{key}.json").write_text("{not-json", encoding="utf-8")
    wrapper_corrupt = DiskCachingProvider(provider, model="m1", cache_dir=corrupt_dir)
    result = wrapper_corrupt.generate_structured_output(
        system_prompt="s", user_prompt="u", response_model=_Out
    )
    assert result.value == "answer-3"
    assert len(provider.calls) == 3


# ---------------------------------------------------------------------------
# Resume / dedupe helpers
# ---------------------------------------------------------------------------


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.write_text(
        "".join(json.dumps(record) + "\n" for record in records), encoding="utf-8"
    )


def test_resume_skips_completed_but_not_infrastructure_failures(tmp_path: Path) -> None:
    path = tmp_path / "B.jsonl"
    _write_jsonl(
        path,
        [
            {"id": "a", "repeat": 1, "infrastructure_failure": False},
            {"id": "b", "repeat": 1, "infrastructure_failure": True},
            {"id": "c", "repeat": 1, "infrastructure_failure": False, "system_failure": True},
            {"id": "a", "repeat": 2, "infrastructure_failure": False},
        ],
    )
    assert completed_keys(path) == {("a", 1), ("c", 1), ("a", 2)}
    assert ("b", 1) not in completed_keys(path)


def test_load_latest_prefers_completed_record_over_infrastructure_record(
    tmp_path: Path,
) -> None:
    path = tmp_path / "B.jsonl"
    _write_jsonl(
        path,
        [
            {"id": "a", "repeat": 1, "infrastructure_failure": True, "tag": "infra-first"},
            {"id": "a", "repeat": 1, "infrastructure_failure": False, "tag": "valid"},
            {"id": "b", "repeat": 1, "infrastructure_failure": False, "tag": "valid"},
            {"id": "b", "repeat": 1, "infrastructure_failure": True, "tag": "infra-late"},
            {"id": "c", "repeat": 1, "infrastructure_failure": True, "tag": "infra-only"},
        ],
    )
    latest = load_latest_records(path)
    by_id = {(record["id"], record["repeat"]): record for record in latest}
    assert by_id[("a", 1)]["tag"] == "valid"
    assert by_id[("b", 1)]["tag"] == "valid"
    assert by_id[("c", 1)]["tag"] == "infra-only"
    assert len(latest) == 3


# ---------------------------------------------------------------------------
# Infrastructure vs system failures / redaction / misc helpers
# ---------------------------------------------------------------------------


class LLMRateLimitError(Exception):
    pass


class LLMTimeoutError(Exception):
    pass


class LLMNetworkError(Exception):
    pass


class LLMAuthenticationError(Exception):
    pass


class SQLGenerationFailedError(Exception):
    pass


def test_infrastructure_failure_classification() -> None:
    assert classify_infrastructure_error(LLMRateLimitError("slow down")) == "rate_limit"
    assert classify_infrastructure_error(LLMTimeoutError("too slow")) == "timeout"
    assert classify_infrastructure_error(LLMNetworkError("connection reset")) == "network"
    assert classify_infrastructure_error(LLMAuthenticationError("bad key")) == "auth"
    assert classify_infrastructure_error(RuntimeError("HTTP 429 too many requests")) == "rate_limit"


def test_system_failures_are_not_classified_as_infrastructure() -> None:
    assert classify_infrastructure_error(SQLGenerationFailedError("network retry exhausted")) is None
    assert classify_infrastructure_error(ValueError("database query returned zero rows")) is None


def test_redact_secrets_removes_explicit_and_pattern_keys() -> None:
    secret = "super-secret-value"
    text = f"provider failed with key {secret} and AIzaSyA1234567890abcdefghijklmnop"
    redacted = redact_secrets(text, [secret])
    assert secret not in redacted
    assert "AIzaSy" not in redacted
    assert "[REDACTED]" in redacted
    assert redact_secrets(None, [secret]) is None


def test_slot_answer_matching_uses_category_aliases_and_never_unrelated_fallback() -> None:
    question = {"id": "q-1", "category": "missing_metric", "question": "Which metric?"}
    assert match_answer_for_question(question, {"metric": "total revenue"}) == "total revenue"
    assert match_answer_for_question(question, {"q-1": "orders"}) == "orders"
    assert match_answer_for_question(question, {"missing_metric": "count"}) == "count"
    assert match_answer_for_question(question, {"time_range": "last 30 days"}) is None
    assert match_answer_for_question(question, {"unrelated": "value"}) is None

    time_question = {"id": "q-2", "category": "missing_time_period"}
    assert match_answer_for_question(time_question, {"time_range": "2017"}) == "2017"

    sorting_question = {"id": "q-3", "category": "unclear_ranking"}
    assert match_answer_for_question(sorting_question, {"sorting": "descending"}) == "descending"


def test_wilson_interval_and_percentile_are_deterministic() -> None:
    low, high = wilson_interval(50, 100)
    assert 0.40 <= low < 0.50 < high <= 0.60
    low0, high0 = wilson_interval(0, 10)
    assert low0 == 0.0
    assert 0.0 < high0 < 1.0
    assert wilson_interval(0, 0) is None

    assert percentile([], 95) is None
    assert percentile([10.0], 95) == 10.0
    assert percentile([50.0, 100.0, 150.0, 200.0, 250.0, 300.0, 400.0, 500.0], 95) == pytest.approx(465.0)
