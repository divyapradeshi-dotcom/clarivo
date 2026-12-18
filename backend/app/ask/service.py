from __future__ import annotations

import logging
import math
import re
import time
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from app.ask.permissions import parse_role_table_permissions
from app.ask.prompts import (
    ASK_ANSWER_SYSTEM_PROMPT,
    ASK_SQL_SYSTEM_PROMPT,
    build_ask_answer_prompt,
    build_ask_sql_prompt,
)
from app.ask.rate_limit import InMemoryRateLimiter
from app.ask.schema_context import build_ask_schema
from app.clarification.clarification_service import ClarificationService
from app.clarification.semantic_layer import SemanticLayer
from app.config import get_settings
from app.llm.base import LLMGenerationConfig, LLMProvider
from app.llm.factory import get_llm_provider
from app.results.chart_selector import ChartSelector
from app.results.formatter import ResultFormatter
from app.schemas.ask_models import (
    AskAnswerOutput,
    AskChart,
    AskClarificationQuestion,
    AskHistoryTurn,
    AskResponse,
    AskSQLOutput,
)
from app.schemas.clarification_models import (
    ClarificationAnalyzeResponse,
    ClarificationAnswer,
    ClarificationQuestion,
)
from app.schemas.result_models import FormattedResult, VisualizationConfig
from app.schemas.schema_models import DatabaseSchema
from app.schemas.sql_models import SQLExecutionResult
from app.services.schema_cache import schema_cache
from app.services.schema_formatter import format_schema_for_llm
from app.sql.allowlist import AllowlistPolicy, SQLAllowlist
from app.sql.executor import (
    SecureSQLExecutor,
    SQLExecutionValidationError,
)

if TYPE_CHECKING:
    from app.ask.history import AskHistoryStore

logger = logging.getLogger(__name__)

DEFAULT_SCHEMA_NAME = "public"
MAX_ANSWER_SAMPLE_ROWS = 20
DEFAULT_CLARIFICATION_MESSAGE = "Happy to help! A few quick questions so I show the right data:"
DEFAULTS_ANSWER_PREFIX = "Showing last 30 days, overall revenue."
DEFAULTS_QUESTION_SUFFIX = (
    "The user skipped clarification and chose the defaults: last 30 days, "
    "overall revenue, no grouping. Answer using those defaults."
)
DEFAULTS_SENTINEL_KEY = "__defaults"
FREE_TEXT_ANSWER_KEY = "__free_text"
MAX_ASK_CLARIFICATION_QUESTIONS = 3
MAX_ASK_CLARIFICATION_OPTIONS = 5
_DEFAULT_REPLY_TOKENS = frozenset({"any", "just show me", "default", "defaults", "use defaults"})

_ANY_NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
_TOKEN_NUMBER_RE = re.compile(r"(?<![\w])\d[\d,]*(?:\.\d+)?")
_CURRENCY_HINTS = (
    "revenue",
    "amount",
    "price",
    "freight",
    "value",
    "sales",
    "cost",
    "paid",
    "payment",
)
_NON_CURRENCY_HINTS = (
    "count",
    "number",
    "num",
    "qty",
    "quantity",
    "installment",
    "score",
    "rating",
    "id",
)
_PERCENT_HINTS = ("percent", "percentage", "pct", "rate", "ratio")


class AskEmptyQuestionError(ValueError):
    """Raised when the user question is empty or whitespace-only."""


class AskGenerationError(RuntimeError):
    """Raised when the assistant cannot produce a valid SQL query for the question."""


class AskPermissionError(PermissionError):
    """Raised when the caller's role is not permitted to query any allowed tables."""


def _current_date_string(timezone_name: str) -> str:
    try:
        zone = ZoneInfo(timezone_name)
    except Exception:
        zone = timezone.utc
    return datetime.now(zone).date().isoformat()


def _humanize_label(name: str) -> str:
    label = name.replace("_", " ").strip()
    if not label:
        return name
    return label[:1].upper() + label[1:]


def _format_plain_number(value: int | float) -> str:
    if isinstance(value, int) or float(value).is_integer():
        return f"{int(value):,}"
    return f"{value:,.2f}"


def _column_tokens(column_name: str) -> tuple[str, ...]:
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", column_name)
    return tuple(
        token for token in re.split(r"[^a-zA-Z0-9]+", spaced.lower()) if token
    )


def _has_token_hint(tokens: tuple[str, ...], hints: tuple[str, ...]) -> bool:
    for token in tokens:
        if token in hints:
            return True
        if len(token) > 2 and token.endswith("s") and token[:-1] in hints:
            return True
    return False


def _format_cell_for_answer(column_name: str, value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if not math.isfinite(float(value)):
            return "NULL"
        tokens = _column_tokens(column_name)
        formatted = _format_plain_number(value)
        is_currency = _has_token_hint(tokens, _CURRENCY_HINTS) and not _has_token_hint(
            tokens, _NON_CURRENCY_HINTS
        )
        if is_currency:
            return f"${formatted}"
        if _has_token_hint(tokens, _PERCENT_HINTS):
            return f"{formatted}%"
        return formatted
    return str(value)


def _parse_number_token(token: str) -> float | None:
    try:
        parsed = float(token.replace(",", ""))
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


class AskService:
    """Orchestrates Ask AI question -> SQL -> validation -> execution -> grounded answer."""

    def __init__(
        self,
        *,
        provider: LLMProvider | None = None,
        schema_provider: Callable[[], DatabaseSchema] | None = None,
        executor: SecureSQLExecutor | None = None,
        rate_limiter: InMemoryRateLimiter | None = None,
        chart_selector: ChartSelector | None = None,
        formatter: ResultFormatter | None = None,
        max_sql_attempts: int | None = None,
        statement_timeout_seconds: float | None = None,
        max_rows: int | None = None,
        answer_timeout_seconds: float | None = None,
        clarification_service: ClarificationService | None = None,
        history_store: AskHistoryStore | None = None,
    ) -> None:
        settings = get_settings()
        self._provider = provider
        self._clarification_service = clarification_service
        self._history_store = history_store
        self._own_clarification_service: ClarificationService | None = None
        self._schema_provider = schema_provider or (
            lambda: schema_cache.get_schema(schema_name=DEFAULT_SCHEMA_NAME)
        )
        self._executor = executor or SecureSQLExecutor()
        self._rate_limiter = rate_limiter
        self._chart_selector = chart_selector or ChartSelector()
        self._formatter = formatter or ResultFormatter()
        self._max_sql_attempts = (
            max_sql_attempts
            if max_sql_attempts is not None
            else 1 + max(0, settings.ASK_SQL_MAX_RETRIES)
        )
        self._statement_timeout_seconds = (
            float(statement_timeout_seconds)
            if statement_timeout_seconds is not None
            else settings.ASK_STATEMENT_TIMEOUT_SECONDS
        )
        self._max_rows = (
            int(max_rows) if max_rows is not None else settings.ASK_MAX_ROWS
        )
        self._answer_timeout_seconds = (
            float(answer_timeout_seconds)
            if answer_timeout_seconds is not None
            else settings.ASK_ANSWER_TIMEOUT_SECONDS
        )
        self._allowed_tables = list(settings.ASK_ALLOWED_TABLES)
        self._role_table_permissions = parse_role_table_permissions(
            settings.ASK_ROLE_ALLOWED_TABLES
        )
        self._hidden_columns = list(settings.ASK_HIDDEN_COLUMNS)
        self._timezone_name = settings.APP_TIMEZONE
        self._llm_config = LLMGenerationConfig(
            temperature=0.0,
            timeout_seconds=settings.SQL_GENERATION_TIMEOUT_SECONDS,
        )
        self._answer_llm_config = LLMGenerationConfig(
            temperature=0.0,
            timeout_seconds=self._answer_timeout_seconds,
            max_retries=0,
        )

    def _get_provider(self) -> LLMProvider:
        if self._provider is None:
            self._provider = get_llm_provider()
        return self._provider

    def answer(
        self,
        *,
        question: str,
        conversation_id: str,
        user_id: uuid.UUID | str,
        role: str,
        clarification_answers: dict[str, str] | None = None,
        history: list[AskHistoryTurn] | None = None,
    ) -> AskResponse:
        """Answer a natural-language question from the read-only business database."""
        start = time.perf_counter()
        if not isinstance(question, str) or not question.strip():
            raise AskEmptyQuestionError("Question must be a non-empty string.")
        normalized_question = question.strip()

        if self._rate_limiter is not None:
            self._rate_limiter.check(str(user_id))

        logger.info(
            "ask.request user_id=%s role=%s conversation_id=%s question=%r",
            user_id,
            role,
            conversation_id,
            normalized_question,
        )

        try:
            response = self._answer_impl(
                question=normalized_question,
                conversation_id=conversation_id,
                role=role,
                clarification_answers=clarification_answers,
                history=history,
            )
            duration_ms = round((time.perf_counter() - start) * 1000.0, 1)
            response = response.model_copy(update={"duration_ms": duration_ms})
            if self._history_store is not None:
                history_user_id = (
                    user_id if isinstance(user_id, uuid.UUID) else uuid.UUID(str(user_id))
                )
                self._history_store.save_turn(
                    user_id=history_user_id,
                    conversation_id=conversation_id,
                    question=normalized_question,
                    response=response,
                )
            logger.info(
                "ask.response conversation_id=%s user_id=%s row_count=%d duration_ms=%.1f sql=%r",
                conversation_id,
                user_id,
                response.row_count,
                duration_ms,
                response.sql,
            )
            return response
        except Exception as exc:
            logger.error(
                "ask.error conversation_id=%s user_id=%s error_type=%s error=%s",
                conversation_id,
                user_id,
                type(exc).__name__,
                exc,
            )
            raise

    def _answer_impl(
        self,
        *,
        question: str,
        conversation_id: str,
        role: str,
        clarification_answers: dict[str, str] | None = None,
        history: list[AskHistoryTurn] | None = None,
    ) -> AskResponse:
        raw_schema = self._schema_provider()
        allowed_tables = self._allowed_tables
        if self._role_table_permissions:
            permitted = self._role_table_permissions.get(role.strip().lower(), frozenset())
            allowed_tables = [
                table for table in allowed_tables if table.lower() in permitted
            ]
        if not allowed_tables:
            raise AskPermissionError(
                f"Your role '{role}' is not permitted to query any allowed tables."
            )
        schema = build_ask_schema(
            raw_schema,
            allowed_tables=allowed_tables,
            hidden_columns=self._hidden_columns,
        )
        if not schema.tables:
            raise AskGenerationError("No allowed tables are available to answer questions.")
        formatted_schema = format_schema_for_llm(schema)
        allowlist = SQLAllowlist.from_database_schema(
            schema,
            policy=AllowlistPolicy(
                allowed_schemas=frozenset({schema.schema_name.strip().lower()})
            ),
        )

        conversation_history = self._normalize_history(history)
        effective_question, defaults_used, clarification_response = self._prepare_question(
            question=question,
            schema=schema,
            conversation_id=conversation_id,
            clarification_answers=clarification_answers,
            conversation_history=conversation_history,
        )
        if clarification_response is not None:
            logger.info(
                "ask.clarification conversation_id=%s questions=%d",
                conversation_id,
                len(clarification_response.questions),
            )
            return clarification_response

        provider = self._get_provider()
        current_date = _current_date_string(self._timezone_name)
        feedback: str | None = None
        last_validation_errors: list[str] = []

        for attempt in range(self._max_sql_attempts):
            llm_sql_output = provider.generate_structured_output(
                system_prompt=ASK_SQL_SYSTEM_PROMPT,
                user_prompt=build_ask_sql_prompt(
                    question=effective_question,
                    formatted_schema=formatted_schema,
                    current_date=current_date,
                    timezone_name=self._timezone_name,
                    validation_feedback=feedback,
                ),
                response_model=AskSQLOutput,
                config=self._llm_config,
            )

            sql = (llm_sql_output.sql or "").strip()
            clarification = (llm_sql_output.clarification or "").strip()

            if not sql and clarification:
                logger.info(
                    "ask.clarification conversation_id=%s row_count=0 clarification=%r",
                    conversation_id,
                    clarification,
                )
                return AskResponse(
                    type="clarification",
                    answer=clarification,
                    message=clarification,
                    sql="",
                    columns=[],
                    rows=[],
                    row_count=0,
                    duration_ms=0.0,
                    verified=False,
                    chart=None,
                    questions=[],
                    error=None,
                )

            logger.info(
                "ask.sql attempt=%d/%d conversation_id=%s sql=%r",
                attempt + 1,
                self._max_sql_attempts,
                conversation_id,
                sql,
            )

            if not sql:
                last_validation_errors = [
                    "The generated sql field was empty and no clarification question was provided."
                ]
                feedback = (
                    "Return one PostgreSQL SELECT query in the sql field, or leave sql empty "
                    "and provide a clear clarifying question in the clarification field."
                )
                logger.warning(
                    "ask.sql_empty attempt=%d/%d conversation_id=%s",
                    attempt + 1,
                    self._max_sql_attempts,
                    conversation_id,
                )
                continue

            validation = self._executor.validate(
                sql=sql,
                schema_name=schema.schema_name,
                allowlist=allowlist,
            )
            if not validation.is_valid or not validation.normalized_sql:
                last_validation_errors = validation.errors or ["SQL validation failed."]
                feedback = (
                    "Fix these SQL validation errors and return a corrected query: "
                    + "; ".join(last_validation_errors[:5])
                )
                logger.warning(
                    "ask.sql_validation_failed attempt=%d/%d conversation_id=%s errors=%s sql=%r",
                    attempt + 1,
                    self._max_sql_attempts,
                    conversation_id,
                    last_validation_errors[:5],
                    sql,
                )
                continue

            try:
                execution = self._executor.execute(
                    sql=sql,
                    schema_name=schema.schema_name,
                    allowlist=allowlist,
                    timeout_seconds=self._statement_timeout_seconds,
                    max_rows=self._max_rows,
                )
            except SQLExecutionValidationError as exc:
                last_validation_errors = exc.errors or ["SQL validation failed."]
                feedback = (
                    "Fix these SQL validation errors and return a corrected query: "
                    + "; ".join(last_validation_errors[:5])
                )
                logger.warning(
                    "ask.sql_execute_validation_failed attempt=%d/%d conversation_id=%s errors=%s",
                    attempt + 1,
                    self._max_sql_attempts,
                    conversation_id,
                    last_validation_errors[:5],
                )
                continue

            return self._build_success_response(
                question=effective_question,
                execution=execution,
                provider=provider,
                defaults_used=defaults_used,
            )

        raise AskGenerationError(
            "Could not generate a valid query for the question"
            + (f": {'; '.join(last_validation_errors[:3])}" if last_validation_errors else ".")
        )

    def _get_clarification_service(self, schema: DatabaseSchema) -> ClarificationService:
        """Return the Phase 6 ClarificationService bound to the filtered Ask schema."""
        if self._clarification_service is not None:
            return self._clarification_service
        if self._own_clarification_service is None:
            semantic_layer = SemanticLayer(schema_provider=lambda _schema_name: schema)
            self._own_clarification_service = ClarificationService(
                provider=self._get_provider(),
                semantic_layer=semantic_layer,
                config=self._llm_config,
            )
        return self._own_clarification_service

    def _prepare_question(
        self,
        *,
        question: str,
        schema: DatabaseSchema,
        conversation_id: str,
        clarification_answers: dict[str, str] | None,
        conversation_history: list[dict[str, str]],
    ) -> tuple[str, bool, AskResponse | None]:
        """Use the Phase 6 clarification engine to classify, resolve, or rewrite the question."""
        if clarification_answers:
            resolver_answers, defaults_requested = self._split_clarification_answers(
                clarification_answers
            )
            if defaults_requested:
                return f"{question}\n\n{DEFAULTS_QUESTION_SUFFIX}", True, None

            if resolver_answers:
                service = self._get_clarification_service(schema)
                answers = [
                    ClarificationAnswer(question_id=key, selected_option=value)
                    for key, value in resolver_answers.items()
                ]
                resolved = service.resolve(
                    answers=answers,
                    original_question=question,
                    session_id=conversation_id,
                )
                rewritten = (resolved.rewritten_question or question).strip() or question

                if resolved.needs_clarification and resolved.remaining_ambiguities:
                    follow_up = service.analyze(
                        question=rewritten,
                        schema_name=schema.schema_name,
                        session_id=conversation_id,
                        conversation_history=conversation_history,
                    )
                    clarification = self._to_clarification_response(follow_up)
                    if clarification is not None:
                        return rewritten, False, clarification
                return rewritten, False, None

        service = self._get_clarification_service(schema)
        analysis = service.analyze(
            question=question,
            schema_name=schema.schema_name,
            session_id=conversation_id,
            conversation_history=conversation_history,
        )
        if analysis.status == "needs_clarification":
            clarification = self._to_clarification_response(analysis)
            if clarification is not None:
                return question, False, clarification
        elif analysis.status == "unsupported":
            reason = (analysis.unsupported_reason or "").strip()
            raise AskGenerationError(
                reason or "The question cannot be answered with the available data."
            )
        rewritten = (analysis.rewritten_question or question).strip()
        return rewritten or question, False, None

    @staticmethod
    def _split_clarification_answers(
        answers: dict[str, str],
    ) -> tuple[dict[str, str], bool]:
        resolver_answers: dict[str, str] = {}
        defaults_requested = False
        for raw_key, raw_value in answers.items():
            key = str(raw_key).strip()
            value = str(raw_value).strip()
            if not key or not value:
                continue
            if key == DEFAULTS_SENTINEL_KEY or value.lower() in _DEFAULT_REPLY_TOKENS:
                defaults_requested = True
                continue
            question_key = "free_text" if key == FREE_TEXT_ANSWER_KEY else key
            resolver_answers[question_key] = value
        return resolver_answers, defaults_requested

    @staticmethod
    def _normalize_history(history: list[AskHistoryTurn] | None) -> list[dict[str, str]]:
        if not history:
            return []
        normalized: list[dict[str, str]] = []
        for turn in history[-20:]:
            role = getattr(turn, "role", None)
            content = getattr(turn, "content", None)
            if isinstance(turn, dict):
                role = role or turn.get("role")
                content = content or turn.get("content")
            if role in {"user", "assistant"} and isinstance(content, str) and content.strip():
                normalized.append({"role": role, "content": content.strip()[:2000]})
        return normalized

    def _to_clarification_response(
        self,
        analysis: ClarificationAnalyzeResponse,
    ) -> AskResponse | None:
        questions = self._map_clarification_questions(analysis.questions)
        if not questions:
            return None
        return AskResponse(
            type="clarification",
            answer=DEFAULT_CLARIFICATION_MESSAGE,
            message=DEFAULT_CLARIFICATION_MESSAGE,
            sql="",
            columns=[],
            rows=[],
            row_count=0,
            duration_ms=0.0,
            verified=False,
            chart=None,
            questions=questions,
            error=None,
        )

    @staticmethod
    def _map_clarification_questions(
        questions: list[ClarificationQuestion],
    ) -> list[AskClarificationQuestion]:
        mapped: list[AskClarificationQuestion] = []
        seen_ids: set[str] = set()
        for question in questions:
            question_id = (question.id or "").strip()
            label = (question.question or "").strip()
            if not question_id or not label or question_id in seen_ids:
                continue
            options: list[str] = []
            for raw_option in question.options or []:
                option = str(raw_option).strip()
                if option and option not in options:
                    options.append(option)
            options = options[:MAX_ASK_CLARIFICATION_OPTIONS]
            if not options:
                continue
            seen_ids.add(question_id)
            mapped.append(
                AskClarificationQuestion(
                    id=question_id[:64],
                    label=label[:200],
                    options=options,
                    multiple=False,
                )
            )
            if len(mapped) >= MAX_ASK_CLARIFICATION_QUESTIONS:
                break
        return mapped

    def _build_success_response(
        self,
        *,
        question: str,
        execution: SQLExecutionResult,
        provider: LLMProvider,
        defaults_used: bool = False,
    ) -> AskResponse:
        formatted = self._formatter.format(execution)
        visualization = self._chart_selector.select(formatted, question=question)
        chart = self._to_ask_chart(visualization)
        answer = self._build_grounded_answer(
            question=question,
            formatted=formatted,
            visualization=visualization,
            chart=chart,
            provider=provider,
        )
        if defaults_used:
            answer = f"{DEFAULTS_ANSWER_PREFIX} {answer}".strip()
        columns = [column.name for column in formatted.columns]
        rows = [
            [row.get(column_name) for column_name in columns]
            for row in formatted.rows
        ]
        return AskResponse(
            type="answer",
            answer=answer,
            message="",
            sql=execution.normalized_sql or "",
            columns=columns,
            rows=rows,
            row_count=formatted.row_count,
            duration_ms=0.0,
            verified=True,
            chart=chart,
            questions=[],
            error=None,
        )

    @staticmethod
    def _to_ask_chart(visualization: VisualizationConfig) -> AskChart | None:
        if (
            visualization.chart_type in {"bar", "line"}
            and visualization.x_field
            and visualization.y_fields
        ):
            return AskChart(
                type=visualization.chart_type,
                x=visualization.x_field,
                y=visualization.y_fields[0],
            )
        return None

    def _build_grounded_answer(
        self,
        *,
        question: str,
        formatted: FormattedResult,
        visualization: VisualizationConfig,
        chart: AskChart | None,
        provider: LLMProvider,
    ) -> str:
        has_any_value = any(
            row.get(column.name) is not None
            for row in formatted.rows
            for column in formatted.columns
        )
        if formatted.row_count == 0 or not has_any_value:
            return "No data found for that question."
        if formatted.row_count == 1:
            return self._deterministic_answer(formatted, visualization)

        columns = [
            {"name": column.name, "data_type": column.data_type}
            for column in formatted.columns
        ]
        sample_rows = formatted.rows[:MAX_ANSWER_SAMPLE_ROWS]
        try:
            answer_output = provider.generate_structured_output(
                system_prompt=ASK_ANSWER_SYSTEM_PROMPT,
                user_prompt=build_ask_answer_prompt(
                    question=question,
                    columns=columns,
                    sample_rows=sample_rows,
                    total_row_count=formatted.row_count,
                    chart=chart.model_dump() if chart is not None else None,
                ),
                response_model=AskAnswerOutput,
                config=self._answer_llm_config,
            )
            candidate = answer_output.answer.strip()
            if candidate and self._numbers_are_grounded(candidate, formatted):
                return candidate
            logger.info("ask.answer_rejected_ungrounded_numbers")
        except Exception as exc:
            logger.warning(
                "ask.answer_generation_failed error_type=%s", type(exc).__name__
            )
        return self._deterministic_answer(formatted, visualization)

    def _deterministic_answer(
        self,
        formatted: FormattedResult,
        visualization: VisualizationConfig,
    ) -> str:
        columns = formatted.columns
        rows = formatted.rows
        if formatted.row_count == 0:
            return "No data found for that question."

        if formatted.row_count == 1:
            row = rows[0]
            if len(columns) == 1:
                column = columns[0]
                return (
                    f"{_humanize_label(column.name)}: "
                    f"{_format_cell_for_answer(column.name, row.get(column.name))}."
                )
            parts = [
                f"{_humanize_label(column.name)}: "
                f"{_format_cell_for_answer(column.name, row.get(column.name))}"
                for column in columns[:5]
            ]
            return f"{'; '.join(parts)}."

        count_label = _format_plain_number(formatted.row_count)
        if (
            visualization.chart_type == "bar"
            and visualization.series
            and visualization.x_field
            and visualization.y_fields
        ):
            top = visualization.series[0]
            x_field = visualization.x_field
            y_field = visualization.y_fields[0]
            return (
                f"Returned {count_label} rows. Top {_humanize_label(x_field)} by "
                f"{_humanize_label(y_field)}: "
                f"{_format_cell_for_answer(x_field, top.get(x_field))} with "
                f"{_humanize_label(y_field)} of "
                f"{_format_cell_for_answer(y_field, top.get(y_field))}."
            )
        if (
            visualization.chart_type == "line"
            and visualization.series
            and visualization.x_field
            and visualization.y_fields
        ):
            first = visualization.series[0]
            last = visualization.series[-1]
            x_field = visualization.x_field
            y_field = visualization.y_fields[0]
            return (
                f"Returned {count_label} rows from "
                f"{_format_cell_for_answer(x_field, first.get(x_field))} to "
                f"{_format_cell_for_answer(x_field, last.get(x_field))}. "
                f"{_humanize_label(y_field)} went from "
                f"{_format_cell_for_answer(y_field, first.get(y_field))} to "
                f"{_format_cell_for_answer(y_field, last.get(y_field))}."
            )

        first_row = rows[0]
        parts = [
            f"{_humanize_label(column.name)}: "
            f"{_format_cell_for_answer(column.name, first_row.get(column.name))}"
            for column in columns[:3]
        ]
        return f"Returned {count_label} rows. First row: {'; '.join(parts)}."

    @staticmethod
    def _numbers_are_grounded(text: str, formatted: FormattedResult) -> bool:
        base_numbers: set[float] = {float(formatted.row_count)}

        for row in formatted.rows:
            for column in formatted.columns:
                value = row.get(column.name)
                if value is None or isinstance(value, bool):
                    continue
                if isinstance(value, (int, float)):
                    number = float(value)
                    if math.isfinite(number):
                        base_numbers.add(number)
                elif isinstance(value, str):
                    for token in _ANY_NUMBER_RE.findall(value):
                        parsed = _parse_number_token(token)
                        if parsed is not None:
                            base_numbers.add(parsed)

        expanded: set[float] = set()
        for number in base_numbers:
            for variant in (
                number,
                round(number),
                round(number, 1),
                round(number, 2),
                number * 100,
                round(number * 100, 2),
                number / 100,
            ):
                if math.isfinite(variant):
                    expanded.add(variant)

        for token in _TOKEN_NUMBER_RE.findall(text):
            parsed = _parse_number_token(token)
            if parsed is None:
                return False
            if not any(
                math.isclose(parsed, allowed, rel_tol=1e-6, abs_tol=1e-6)
                for allowed in expanded
            ):
                return False
        return True
