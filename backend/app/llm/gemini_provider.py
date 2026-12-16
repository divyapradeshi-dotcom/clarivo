import logging
import math
import re
import time
from collections.abc import Callable
from typing import Any, TypeVar

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.llm.base import LLMGenerationConfig, LLMProvider
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMNetworkError,
    LLMRateLimitError,
    LLMResponseValidationError,
    LLMTimeoutError,
)

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


_DURATION_TOKEN_RE = re.compile(r"(\d+(?:\.\d+)?)(ms|s|m|h|d)", re.IGNORECASE)
_DURATION_FULL_RE = re.compile(r"(?:\d+(?:\.\d+)?(?:ms|s|m|h|d))+", re.IGNORECASE)
_RETRY_IN_TEXT_RE = re.compile(
    r"retry\s+in\s+([0-9]+(?:\.[0-9]+)?(?:ms|s|m|h|d)(?:\s*[0-9]+(?:\.[0-9]+)?(?:ms|s|m|h|d))*)",
    re.IGNORECASE,
)
_DAILY_QUOTA_MARKERS = (
    "perday",
    "per_day",
    "per day",
    "requestsperday",
    "tokensperday",
    "daily quota",
    "daily limit",
    "limit: 0",
)
_DURATION_UNIT_SECONDS = {
    "ms": 0.001,
    "s": 1.0,
    "m": 60.0,
    "h": 3600.0,
    "d": 86400.0,
}


def _sanitize_error_message(message: str, api_key: str | None = None) -> str:
    """Redact API keys from diagnostic error messages."""
    sanitized = message
    if api_key and api_key in sanitized:
        sanitized = sanitized.replace(api_key, "[REDACTED]")
    return sanitized


def _parse_duration_seconds(value: Any) -> float | None:
    """Parse a numeric or Google-style duration string (e.g. '16h', '57600s', '2m30s') into seconds."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        num = float(value)
        return num if math.isfinite(num) and num >= 0 else None
    if not isinstance(value, str):
        return None

    stripped = value.strip()
    if not stripped:
        return None

    try:
        num = float(stripped)
        return num if math.isfinite(num) and num >= 0 else None
    except ValueError:
        pass

    compact = re.sub(r"\s+", "", stripped)
    if not _DURATION_FULL_RE.fullmatch(compact):
        return None

    total = 0.0
    for amount_str, unit in _DURATION_TOKEN_RE.findall(compact):
        total += float(amount_str) * _DURATION_UNIT_SECONDS[unit.lower()]
    return total if math.isfinite(total) and total >= 0 else None


def _iter_error_details(details: Any) -> list[dict[str, Any]]:
    """Extract structured RPC detail objects from a google-genai APIError details payload."""
    if not isinstance(details, dict):
        return []
    error_obj = details.get("error")
    raw_list = error_obj.get("details") if isinstance(error_obj, dict) else details.get("details")
    if not isinstance(raw_list, list):
        return []
    return [item for item in raw_list if isinstance(item, dict)]


def _extract_retry_delay_seconds(exc: genai_errors.APIError) -> float | None:
    """Extract suggested retry delay in seconds from RetryInfo, Retry-After header, or error message."""
    for item in _iter_error_details(getattr(exc, "details", None)):
        type_name = str(item.get("@type", ""))
        if "RetryInfo" in type_name:
            parsed = _parse_duration_seconds(item.get("retryDelay"))
            if parsed is not None:
                return parsed

    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None) if response is not None else None
    if headers is not None and hasattr(headers, "items"):
        for key, val in headers.items():
            if str(key).lower() == "retry-after":
                parsed = _parse_duration_seconds(val)
                if parsed is not None:
                    return parsed

    msg_text = str(getattr(exc, "message", None) or str(exc))
    match = _RETRY_IN_TEXT_RE.search(msg_text)
    if match:
        parsed = _parse_duration_seconds(match.group(1))
        if parsed is not None:
            return parsed

    return None


def _is_daily_quota_exhausted(
    exc: genai_errors.APIError,
    retry_delay_seconds: float | None,
    max_retry_delay_seconds: float,
) -> bool:
    """Return True when a 429 RESOURCE_EXHAUSTED error represents daily/non-transient quota exhaustion."""
    if retry_delay_seconds is not None and retry_delay_seconds > max_retry_delay_seconds:
        return True

    for item in _iter_error_details(getattr(exc, "details", None)):
        type_name = str(item.get("@type", ""))
        if "QuotaFailure" in type_name:
            violations = item.get("violations")
            if isinstance(violations, list):
                for violation in violations:
                    if not isinstance(violation, dict):
                        continue
                    if str(violation.get("quotaValue", "")).strip() == "0":
                        return True
                    combined = " ".join(
                        str(violation.get(k, ""))
                        for k in ("quotaId", "quotaMetric", "description")
                    ).lower()
                    if any(marker in combined for marker in _DAILY_QUOTA_MARKERS):
                        return True

    msg_lower = f"{getattr(exc, 'message', '') or ''} {str(exc)}".lower()
    return any(marker in msg_lower for marker in _DAILY_QUOTA_MARKERS)


def _format_duration_human(seconds: float) -> str:
    """Format seconds into a concise human-readable duration."""
    if seconds >= 3600:
        return f"~{seconds / 3600:.1f}h ({int(round(seconds))}s)"
    if seconds >= 60:
        return f"~{seconds / 60:.1f}m ({int(round(seconds))}s)"
    return f"{seconds:.1f}s"


def _classify_gemini_error(
    exc: Exception,
    *,
    max_retry_delay_seconds: float = 60.0,
) -> tuple[Exception, bool, float | None]:
    """Map SDK and transport exceptions to (provider_exception, is_retryable, retry_delay_seconds)."""
    if isinstance(exc, (LLMConfigurationError, LLMAuthenticationError, LLMResponseValidationError)):
        return exc, False, None

    exc_name = type(exc).__name__
    exc_name_lower = exc_name.lower()

    if isinstance(exc, TimeoutError) or exc_name_lower in {
        "readtimeout",
        "connecttimeout",
        "writetimeout",
        "pooltimeout",
        "timeoutexception",
    }:
        return LLMTimeoutError(f"Gemini request timed out ({exc_name})."), True, None

    if isinstance(exc, (ConnectionError, OSError)) or exc_name_lower in {
        "connecterror",
        "networkerror",
        "remoteprotocolerror",
        "protocolerror",
    }:
        return LLMNetworkError(f"Network error while communicating with Gemini ({exc_name})."), True, None

    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        status = str(getattr(exc, "status", "") or "").upper()
        message = str(exc)
        upper_msg = message.upper()

        if code in (401, 403) or "API_KEY_INVALID" in upper_msg or status in {"UNAUTHENTICATED", "PERMISSION_DENIED"}:
            return LLMAuthenticationError("Gemini authentication failed. Check GEMINI_API_KEY."), False, None

        if code == 429 or status == "RESOURCE_EXHAUSTED":
            retry_delay = _extract_retry_delay_seconds(exc)
            if _is_daily_quota_exhausted(exc, retry_delay, max_retry_delay_seconds):
                if retry_delay is not None:
                    msg = (
                        f"Gemini daily quota exhausted. Retry after {_format_duration_human(retry_delay)} "
                        "or check your Gemini API plan and billing."
                    )
                else:
                    msg = (
                        "Gemini daily quota exhausted. Please wait for the daily quota reset "
                        "or check your Gemini API plan and billing."
                    )
                return LLMRateLimitError(msg), False, retry_delay

            if retry_delay is not None:
                msg = (
                    f"Gemini temporary rate limit exceeded "
                    f"(suggested retry delay: {_format_duration_human(retry_delay)})."
                )
            else:
                msg = "Gemini rate limit or quota exceeded."
            return LLMRateLimitError(msg), True, retry_delay

        if code in (408, 504) or status == "DEADLINE_EXCEEDED":
            return LLMTimeoutError(f"Gemini API deadline exceeded (HTTP {code or status})."), True, None

        if code in (400, 404):
            return LLMConfigurationError(f"Invalid Gemini request or model configuration (HTTP {code})."), False, None

        if code is not None and 500 <= code < 600:
            return LLMNetworkError(f"Gemini upstream server error (HTTP {code})."), True, None

        return LLMNetworkError(f"Gemini API error (HTTP {code or 'unknown'}, status={status or 'unknown'})."), True, None

    return LLMNetworkError(f"Unexpected Gemini SDK transport error ({exc_name})."), True, None


class GeminiProvider(LLMProvider):
    """Google Gemini structured-output provider using the official google-genai SDK."""

    def __init__(
        self,
        *,
        api_key: str | None,
        model: str,
        timeout_seconds: float = 30.0,
        max_retries: int = 3,
        base_backoff_seconds: float = 1.0,
        max_retry_delay_seconds: float = 60.0,
        client_factory: Callable[[str, int], Any] | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        if not api_key or not api_key.strip():
            raise LLMConfigurationError("GEMINI_API_KEY is required for GeminiProvider.")
        if not model or not model.strip():
            raise LLMConfigurationError("GEMINI_MODEL is required for GeminiProvider.")
        if timeout_seconds <= 0:
            raise LLMConfigurationError("LLM_TIMEOUT_SECONDS must be greater than 0.")
        if max_retries < 0:
            raise LLMConfigurationError("LLM_MAX_RETRIES must be 0 or greater.")
        if max_retry_delay_seconds <= 0:
            raise LLMConfigurationError("max_retry_delay_seconds must be greater than 0.")

        self._api_key = api_key.strip()
        self._model = model.strip()
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries
        self._base_backoff_seconds = base_backoff_seconds
        self._max_retry_delay_seconds = max_retry_delay_seconds
        self._sleep_fn = sleep_fn
        self._client_factory = client_factory or self._default_client_factory
        self._default_client = self._client_factory(
            self._api_key,
            self._to_timeout_ms(self._timeout_seconds),
        )

    @staticmethod
    def _default_client_factory(api_key: str, timeout_ms: int) -> genai.Client:
        return genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )

    @staticmethod
    def _to_timeout_ms(timeout_seconds: float) -> int:
        return max(1, int(timeout_seconds * 1000))

    def _get_client(self, timeout_seconds: float) -> Any:
        if timeout_seconds == self._timeout_seconds:
            return self._default_client
        return self._client_factory(self._api_key, self._to_timeout_ms(timeout_seconds))

    def generate_structured_output(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        config: LLMGenerationConfig | None = None,
    ) -> T:
        effective_config = config or LLMGenerationConfig()
        timeout_seconds = (
            effective_config.timeout_seconds
            if effective_config.timeout_seconds is not None
            else self._timeout_seconds
        )
        max_retries = (
            effective_config.max_retries
            if effective_config.max_retries is not None
            else self._max_retries
        )

        client = self._get_client(timeout_seconds)
        gen_config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=effective_config.temperature,
            max_output_tokens=effective_config.max_output_tokens,
            response_mime_type="application/json",
            response_json_schema=response_model.model_json_schema(),
        )

        last_error: Exception | None = None
        for attempt in range(max_retries + 1):
            try:
                response = client.models.generate_content(
                    model=self._model,
                    contents=user_prompt,
                    config=gen_config,
                )
                return self._parse_and_validate(response, response_model)
            except LLMResponseValidationError:
                raise
            except Exception as raw_exc:
                sanitized_msg = _sanitize_error_message(str(raw_exc), self._api_key)
                mapped_exc, is_retryable, retry_delay_seconds = _classify_gemini_error(
                    raw_exc,
                    max_retry_delay_seconds=self._max_retry_delay_seconds,
                )
                last_error = mapped_exc

                logger.warning(
                    "Gemini raw exception (attempt=%d/%d, raw_type=%s, mapped_type=%s, retryable=%s): %s",
                    attempt + 1,
                    max_retries + 1,
                    type(raw_exc).__name__,
                    type(mapped_exc).__name__,
                    is_retryable,
                    sanitized_msg,
                )

                if not is_retryable or attempt >= max_retries:
                    logger.warning(
                        "Gemini request failed permanently or exhausted retries (attempt=%d/%d, error=%s).",
                        attempt + 1,
                        max_retries + 1,
                        type(mapped_exc).__name__,
                    )
                    raise mapped_exc from raw_exc

                backoff_delay = self._base_backoff_seconds * (2**attempt)
                delay = (
                    min(self._max_retry_delay_seconds, max(backoff_delay, retry_delay_seconds))
                    if retry_delay_seconds is not None and retry_delay_seconds > 0
                    else backoff_delay
                )
                logger.warning(
                    "Transient Gemini error (attempt=%d/%d, error=%s). Retrying in %.2fs.",
                    attempt + 1,
                    max_retries + 1,
                    type(mapped_exc).__name__,
                    delay,
                )
                self._sleep_fn(delay)

        assert last_error is not None  # pragma: no cover
        raise last_error

    @staticmethod
    def _parse_and_validate(response: Any, response_model: type[T]) -> T:
        raw_text = getattr(response, "text", None)
        if not raw_text or not isinstance(raw_text, str) or not raw_text.strip():
            raise LLMResponseValidationError("Gemini returned an empty response payload.")

        try:
            return response_model.model_validate_json(raw_text)
        except ValidationError as exc:
            raise LLMResponseValidationError(
                f"Gemini response failed {response_model.__name__} validation."
            ) from exc
        except ValueError as exc:
            raise LLMResponseValidationError("Gemini response was not valid JSON.") from exc