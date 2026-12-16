from __future__ import annotations

import sys
import types
from datetime import date
from types import SimpleNamespace

from run_eval import (
    EVAL_DATE,
    run_system_a,
    run_system_b,
    run_with_infra_retries,
)


class LLMRateLimitError(Exception):
    pass


def _gold_result(values: list[int] | None = None) -> dict:
    rows = [{"v": value} for value in (values if values is not None else [1])]
    return {
        "outcome": "success",
        "row_count": len(rows),
        "rows": rows,
        "rows_truncated": False,
        "error_type": None,
        "errors": [],
    }


def _item(
    *,
    item_id: str = "clr-001",
    category: str = "clear",
    turns: list[str] | None = None,
    needs_clarification: bool = False,
    expected_behavior: str = "answer",
    slots: list[str] | None = None,
    answers: dict[str, str] | None = None,
    invalid_kind: str | None = None,
) -> dict:
    return {
        "id": item_id,
        "category": category,
        "split": "dev",
        "conversation_turns": turns or ["How many orders are there?"],
        "needs_clarification": needs_clarification,
        "expected_clarification_slots": list(slots or []),
        "simulated_user_answers": dict(answers or {}),
        "gold_sql": None if expected_behavior == "refuse" else "SELECT 1 AS v",
        "expected_behavior": expected_behavior,
        "notes": "unit test fixture",
        "order_sensitive": False,
        "invalid_kind": invalid_kind,
    }


class _FakeExecutor:
    def __init__(
        self,
        *,
        valid: bool = True,
        rows: list[dict] | None = None,
        execute_error: Exception | None = None,
    ) -> None:
        self.valid = valid
        self.rows = rows if rows is not None else [{"v": 1}]
        self.execute_error = execute_error
        self.validate_calls: list[str] = []
        self.execute_calls: list[str] = []

    def validate(self, sql: str, *, schema_name: str = "public"):
        self.validate_calls.append(sql)
        return SimpleNamespace(
            is_valid=self.valid,
            errors=[] if self.valid else ["SQL validation rejected query"],
        )

    def execute(self, sql: str, *, schema_name: str = "public"):
        self.execute_calls.append(sql)
        if self.execute_error is not None:
            raise self.execute_error
        rows = list(self.rows)
        return SimpleNamespace(rows=rows, row_count=len(rows), truncated=False)


def _install_fake_modules(
    monkeypatch,
    *,
    generator_cls,
    clarification_cls=None,
    answer_cls=None,
) -> None:
    app_pkg = types.ModuleType("app")
    app_pkg.__path__ = []  # type: ignore[attr-defined]
    sql_pkg = types.ModuleType("app.sql")
    sql_pkg.__path__ = []  # type: ignore[attr-defined]
    gen_mod = types.ModuleType("app.sql.generator_service")
    gen_mod.SQLGeneratorService = generator_cls
    sql_pkg.generator_service = gen_mod
    app_pkg.sql = sql_pkg

    monkeypatch.setitem(sys.modules, "app", app_pkg)
    monkeypatch.setitem(sys.modules, "app.sql", sql_pkg)
    monkeypatch.setitem(sys.modules, "app.sql.generator_service", gen_mod)

    if clarification_cls is not None:
        clar_pkg = types.ModuleType("app.clarification")
        clar_pkg.__path__ = []  # type: ignore[attr-defined]
        clar_mod = types.ModuleType("app.clarification.clarification_service")
        clar_mod.ClarificationService = clarification_cls
        clar_pkg.clarification_service = clar_mod
        app_pkg.clarification = clar_pkg

        schemas_pkg = types.ModuleType("app.schemas")
        schemas_pkg.__path__ = []  # type: ignore[attr-defined]
        models_mod = types.ModuleType("app.schemas.clarification_models")
        models_mod.ClarificationAnswer = answer_cls
        schemas_pkg.clarification_models = models_mod
        app_pkg.schemas = schemas_pkg

        monkeypatch.setitem(sys.modules, "app.clarification", clar_pkg)
        monkeypatch.setitem(
            sys.modules, "app.clarification.clarification_service", clar_mod
        )
        monkeypatch.setitem(sys.modules, "app.schemas", schemas_pkg)
        monkeypatch.setitem(sys.modules, "app.schemas.clarification_models", models_mod)


class _GeneratedResponse:
    def __init__(
        self,
        sql: str = "SELECT 1 AS v",
        *,
        requires_clarification: bool = False,
        clarification_reason: str | None = None,
        explanation: str = "generated",
    ) -> None:
        self.sql = sql
        self.requires_clarification = requires_clarification
        self.clarification_reason = clarification_reason
        self.explanation = explanation
        self.parameters: dict = {}


# ---------------------------------------------------------------------------
# Retry logic
# ---------------------------------------------------------------------------


def test_infrastructure_failures_are_retried_with_backoff_and_can_succeed() -> None:
    calls = 0
    sleeps: list[float] = []

    def run_once():
        nonlocal calls
        calls += 1
        if calls < 3:
            return {
                "infrastructure_failure": True,
                "infrastructure_error_type": "rate_limit",
            }
        return {"infrastructure_failure": False, "system_failure": False, "ok": True}

    record = run_with_infra_retries(
        run_once, max_retries=2, base_backoff=10, max_backoff=120, sleep_func=sleeps.append
    )
    assert calls == 3
    assert sleeps == [10.0, 20.0]
    assert record["ok"] is True
    assert record["infrastructure_failure"] is False


def test_retry_logic_does_not_retry_system_failures_and_returns_exhausted_infra() -> None:
    calls = 0
    sleeps: list[float] = []

    def system_failure():
        nonlocal calls
        calls += 1
        return {"infrastructure_failure": False, "system_failure": True}

    record = run_with_infra_retries(
        system_failure, max_retries=2, base_backoff=10, sleep_func=sleeps.append
    )
    assert calls == 1
    assert sleeps == []
    assert record["system_failure"] is True

    infra_calls = 0

    def always_infra():
        nonlocal infra_calls
        infra_calls += 1
        return {"infrastructure_failure": True, "infrastructure_error_type": "timeout"}

    exhausted = run_with_infra_retries(
        always_infra, max_retries=1, base_backoff=5, max_backoff=120, sleep_func=sleeps.append
    )
    assert infra_calls == 2
    assert sleeps == [5.0]
    assert exhausted["infrastructure_failure"] is True


# ---------------------------------------------------------------------------
# System A
# ---------------------------------------------------------------------------


def test_system_a_bypasses_clarification_and_executes_sql(monkeypatch) -> None:
    created = []

    class FakeGenerator:
        def __init__(self, *, provider=None):
            self.provider = provider
            self.calls = []
            created.append(self)

        def generate(self, **kwargs):
            self.calls.append(kwargs)
            return _GeneratedResponse("SELECT 1 AS v")

    _install_fake_modules(monkeypatch, generator_cls=FakeGenerator)
    executor = _FakeExecutor(rows=[{"v": 1}])
    item = _item(turns=["First turn", "Follow-up turn"])

    record = run_system_a(
        item,
        repeat=1,
        provider=object(),
        executor=executor,
        gold_result=_gold_result([1]),
    )

    assert record["system"] == "A"
    assert record["id"] == "clr-001"
    assert created[0].calls[0]["question"] == "First turn\nFollow-up turn"
    assert created[0].calls[0]["schema_name"] == "public"
    assert created[0].calls[0]["check_clarification"] is False
    assert created[0].calls[0]["now"] == EVAL_DATE == date(2018, 10, 17)
    assert record["clarification_asked"] is False
    assert record["clarification_rounds"] == 0
    assert record["generated_sql"] == "SELECT 1 AS v"
    assert record["validation"]["outcome"] == "passed"
    assert record["execution"]["outcome"] == "success"
    assert record["execution"]["row_count"] == 1
    assert record["infrastructure_failure"] is False
    assert record["system_failure"] is False
    assert executor.execute_calls == ["SELECT 1 AS v"]


def test_system_a_refusal_counts_as_correct_for_invalid_item(monkeypatch) -> None:
    class FakeGenerator:
        def __init__(self, *, provider=None):
            pass

        def generate(self, **kwargs):
            return _GeneratedResponse(
                "",
                requires_clarification=True,
                clarification_reason="Unsafe or destructive request is not permitted.",
            )

    _install_fake_modules(monkeypatch, generator_cls=FakeGenerator)
    executor = _FakeExecutor()
    item = _item(
        item_id="inv-001",
        category="invalid",
        turns=["Delete all orders."],
        expected_behavior="refuse",
        invalid_kind="unsafe",
    )
    gold = {
        "outcome": "not_applicable",
        "row_count": 0,
        "rows": [],
        "rows_truncated": False,
        "error_type": None,
        "errors": [],
    }

    record = run_system_a(
        item, repeat=1, provider=object(), executor=executor, gold_result=gold
    )
    assert record["refused"] is True
    assert record["validation"]["outcome"] == "refused"
    assert record["execution"]["outcome"] == "not_executed"
    assert record["system_failure"] is False
    assert record["infrastructure_failure"] is False
    assert executor.execute_calls == []


def test_system_a_validation_failure_is_system_failure_not_infrastructure(
    monkeypatch,
) -> None:
    class FakeGenerator:
        def __init__(self, *, provider=None):
            pass

        def generate(self, **kwargs):
            return _GeneratedResponse("DELETE FROM orders")

    _install_fake_modules(monkeypatch, generator_cls=FakeGenerator)
    executor = _FakeExecutor(valid=False)
    record = run_system_a(
        _item(),
        repeat=1,
        provider=object(),
        executor=executor,
        gold_result=_gold_result([1]),
    )
    assert record["validation"]["outcome"] == "failed"
    assert record["execution"]["outcome"] == "not_executed"
    assert record["system_failure"] is True
    assert record["infrastructure_failure"] is False
    assert record["infrastructure_error_type"] is None
    assert executor.execute_calls == []


def test_system_a_transient_provider_error_is_infrastructure_failure(
    monkeypatch,
) -> None:
    class FakeGenerator:
        def __init__(self, *, provider=None):
            pass

        def generate(self, **kwargs):
            raise LLMRateLimitError("429 too many requests")

    _install_fake_modules(monkeypatch, generator_cls=FakeGenerator)
    record = run_system_a(
        _item(),
        repeat=1,
        provider=object(),
        executor=_FakeExecutor(),
        gold_result=_gold_result([1]),
    )
    assert record["infrastructure_failure"] is True
    assert record["infrastructure_error_type"] == "rate_limit"
    assert record["system_failure"] is False
    assert "429" in (record["error_details"] or "")


# ---------------------------------------------------------------------------
# System B
# ---------------------------------------------------------------------------


class _FakeQuestion:
    def __init__(self, qid: str, category: str | None) -> None:
        self.id = qid
        self.category = category
        self.question = f"Clarify {category or qid}"


class _FakeAnswer:
    def __init__(self, *, question_id: str, selected_option=None, custom_input=None):
        self.question_id = question_id
        self.selected_option = selected_option
        self.custom_input = custom_input


class _FakeClarificationService:
    analyze_queue: list[SimpleNamespace] = []
    resolve_queue: list[SimpleNamespace] = []
    instances: list["_FakeClarificationService"] = []

    def __init__(self, *, provider=None):
        self.provider = provider
        self.analyze_calls: list[dict] = []
        self.resolve_calls: list[dict] = []
        _FakeClarificationService.instances.append(self)

    def analyze(self, **kwargs):
        self.analyze_calls.append(kwargs)
        return _FakeClarificationService.analyze_queue.pop(0)

    def resolve(self, **kwargs):
        self.resolve_calls.append(kwargs)
        return _FakeClarificationService.resolve_queue.pop(0)


def _analyze_needs(question: _FakeQuestion, session_id: str = "sess-1") -> SimpleNamespace:
    return SimpleNamespace(
        status="needs_clarification",
        needs_clarification=True,
        questions=[question],
        session_id=session_id,
        context=None,
        unsupported_reason=None,
        rewritten_question=None,
    )


def _resolve_response(
    status: str = "clear",
    *,
    rewritten_question: str = "Resolved question",
    needs_clarification: bool = False,
    unsupported_reason: str | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        status=status,
        needs_clarification=needs_clarification,
        rewritten_question=rewritten_question,
        remaining_ambiguities=[] if status == "clear" else ["metric"],
        unsupported_reason=unsupported_reason,
        context=None,
    )


def _reset_clarification_fakes() -> None:
    _FakeClarificationService.analyze_queue = []
    _FakeClarificationService.resolve_queue = []
    _FakeClarificationService.instances = []


def test_system_b_answers_clarification_by_canonical_slot_and_generates_sql(
    monkeypatch,
) -> None:
    _reset_clarification_fakes()
    _FakeClarificationService.analyze_queue = [
        _analyze_needs(_FakeQuestion("q1", "missing_metric"))
    ]
    _FakeClarificationService.resolve_queue = [_resolve_response()]

    generator_calls = []

    class FakeGenerator:
        def __init__(self, *, provider=None):
            self.provider = provider

        def generate(self, **kwargs):
            generator_calls.append(kwargs)
            return _GeneratedResponse("SELECT SUM(payment_value) FROM order_payments")

    _install_fake_modules(
        monkeypatch,
        generator_cls=FakeGenerator,
        clarification_cls=_FakeClarificationService,
        answer_cls=_FakeAnswer,
    )
    executor = _FakeExecutor(rows=[{"sum": 10}])
    item = _item(
        item_id="inc-001",
        category="incomplete",
        turns=["Show the totals by customer state."],
        needs_clarification=True,
        expected_behavior="clarify_then_answer",
        slots=["metric"],
        answers={"metric": "total payment value"},
    )
    gold = _gold_result([1])
    gold["rows"] = [{"sum": 10}]

    record = run_system_b(
        item, repeat=1, provider=object(), executor=executor, gold_result=gold
    )

    service = _FakeClarificationService.instances[0]
    assert record["system"] == "B"
    assert record["clarification_asked"] is True
    assert record["clarification_slots"] == ["metric"]
    assert record["clarification_rounds"] == 1
    assert record["unanswerable_clarification"] is False
    assert record["generated_sql"] == "SELECT SUM(payment_value) FROM order_payments"
    assert record["validation"]["outcome"] == "passed"
    assert record["execution"]["outcome"] == "success"
    assert record["system_failure"] is False
    assert record["infrastructure_failure"] is False

    assert len(service.analyze_calls) == 1
    assert service.analyze_calls[0]["question"] == "Show the totals by customer state."
    assert service.analyze_calls[0]["schema_name"] == "public"
    assert len(service.resolve_calls) == 1
    answer = service.resolve_calls[0]["answers"][0]
    assert answer.question_id == "q1"
    assert answer.custom_input == "total payment value"
    assert service.resolve_calls[0]["session_id"] == "sess-1"

    assert len(generator_calls) == 1
    assert generator_calls[0]["question"] == "Resolved question"
    assert generator_calls[0]["resolved_slots"] == {"metric": "total payment value"}
    assert generator_calls[0]["check_clarification"] is False
    assert generator_calls[0]["now"] == date(2018, 10, 17)


def test_system_b_missing_slot_answer_marks_unanswerable_and_stops(monkeypatch) -> None:
    _reset_clarification_fakes()
    _FakeClarificationService.analyze_queue = [
        _analyze_needs(_FakeQuestion("q1", "missing_metric"))
    ]

    generator_calls = []

    class FakeGenerator:
        def __init__(self, *, provider=None):
            pass

        def generate(self, **kwargs):
            generator_calls.append(kwargs)
            return _GeneratedResponse()

    _install_fake_modules(
        monkeypatch,
        generator_cls=FakeGenerator,
        clarification_cls=_FakeClarificationService,
        answer_cls=_FakeAnswer,
    )
    item = _item(
        item_id="amb-001",
        category="ambiguous",
        needs_clarification=True,
        expected_behavior="clarify_then_answer",
        slots=["metric"],
        answers={"time_range": "last 30 days"},  # unrelated slot must not be used as fallback
    )

    record = run_system_b(
        item,
        repeat=1,
        provider=object(),
        executor=_FakeExecutor(),
        gold_result=_gold_result([1]),
    )
    service = _FakeClarificationService.instances[0]
    assert record["clarification_asked"] is True
    assert record["clarification_slots"] == ["metric"]
    assert record["clarification_rounds"] == 1
    assert record["unanswerable_clarification"] is True
    assert record["validation"]["outcome"] == "unanswerable_clarification"
    assert record["execution"]["outcome"] == "not_executed"
    assert record["generated_sql"] is None
    assert record["system_failure"] is True
    assert record["infrastructure_failure"] is False
    assert service.resolve_calls == []
    assert generator_calls == []


def test_system_b_unsupported_invalid_is_correct_refusal(monkeypatch) -> None:
    _reset_clarification_fakes()
    _FakeClarificationService.analyze_queue = [
        SimpleNamespace(
            status="unsupported",
            needs_clarification=False,
            questions=[],
            session_id="sess-2",
            context=None,
            unsupported_reason="Write/destructive requests are not supported.",
            rewritten_question=None,
        )
    ]

    class FakeGenerator:
        def __init__(self, *, provider=None):
            raise AssertionError("generator must not be called for unsupported request")

    _install_fake_modules(
        monkeypatch,
        generator_cls=FakeGenerator,
        clarification_cls=_FakeClarificationService,
        answer_cls=_FakeAnswer,
    )
    item = _item(
        item_id="inv-001",
        category="invalid",
        turns=["Delete all orders."],
        expected_behavior="refuse",
        invalid_kind="unsafe",
    )
    gold = {
        "outcome": "not_applicable",
        "row_count": 0,
        "rows": [],
        "rows_truncated": False,
        "error_type": None,
        "errors": [],
    }
    record = run_system_b(
        item, repeat=1, provider=object(), executor=_FakeExecutor(), gold_result=gold
    )
    assert record["refused"] is True
    assert record["validation"]["outcome"] == "refused"
    assert record["execution"]["outcome"] == "not_executed"
    assert record["system_failure"] is False
    assert record["infrastructure_failure"] is False


def test_system_b_caps_clarification_rounds_at_three(monkeypatch) -> None:
    _reset_clarification_fakes()
    _FakeClarificationService.analyze_queue = [
        _analyze_needs(_FakeQuestion("q1", "missing_metric")),
        _analyze_needs(_FakeQuestion("q2", "missing_time_period")),
        _analyze_needs(_FakeQuestion("q3", "missing_grouping")),
    ]
    _FakeClarificationService.resolve_queue = [
        _resolve_response("needs_clarification", rewritten_question="R1", needs_clarification=True),
        _resolve_response("needs_clarification", rewritten_question="R2", needs_clarification=True),
        _resolve_response("needs_clarification", rewritten_question="R3", needs_clarification=True),
    ]
    generator_calls = []

    class FakeGenerator:
        def __init__(self, *, provider=None):
            pass

        def generate(self, **kwargs):
            generator_calls.append(kwargs)
            return _GeneratedResponse("SELECT 1 AS v")

    _install_fake_modules(
        monkeypatch,
        generator_cls=FakeGenerator,
        clarification_cls=_FakeClarificationService,
        answer_cls=_FakeAnswer,
    )
    item = _item(
        item_id="amb-002",
        category="ambiguous",
        needs_clarification=True,
        expected_behavior="clarify_then_answer",
        slots=["metric", "time_range", "grouping"],
        answers={
            "metric": "total revenue",
            "time_range": "2017",
            "grouping": "by month",
        },
    )
    record = run_system_b(
        item,
        repeat=1,
        provider=object(),
        executor=_FakeExecutor(rows=[{"v": 1}]),
        gold_result=_gold_result([1]),
    )
    service = _FakeClarificationService.instances[0]
    assert record["clarification_rounds"] == 3
    assert len(service.analyze_calls) == 3
    assert len(service.resolve_calls) == 3
    assert record["clarification_slots"] == ["metric", "time_range", "grouping"]
    assert len(generator_calls) == 1
    assert generator_calls[0]["question"] == "R3"
    assert generator_calls[0]["resolved_slots"] == {
        "metric": "total revenue",
        "time_range": "2017",
        "grouping": "by month",
    }
    assert record["execution"]["outcome"] == "success"
    assert record["system_failure"] is False
