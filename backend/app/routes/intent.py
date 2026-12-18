from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import get_current_user
from app.intent.analyzer import EmptyIntentInputError, IntentAnalyzer
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMError,
    LLMNetworkError,
    LLMRateLimitError,
    LLMResponseValidationError,
    LLMTimeoutError,
)
from app.schemas.intent_models import IntentAnalysis, IntentAnalyzeRequest

router = APIRouter(
    prefix="/api/intent",
    tags=["intent"],
    dependencies=[Depends(get_current_user)],
)


def get_intent_analyzer() -> IntentAnalyzer:
    """FastAPI dependency returning an IntentAnalyzer instance."""
    return IntentAnalyzer()


@router.post("/analyze", response_model=IntentAnalysis)
def analyze_intent(
    payload: IntentAnalyzeRequest,
    analyzer: IntentAnalyzer = Depends(get_intent_analyzer),
) -> IntentAnalysis:
    """Classify a natural-language user question into a Clarivo intent category."""
    try:
        return analyzer.analyze(
            question=payload.question,
            schema_name=payload.schema_name,
        )
    except EmptyIntentInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except LLMRateLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        ) from exc
    except LLMTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        ) from exc
    except (LLMConfigurationError, LLMAuthenticationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except (LLMNetworkError, LLMResponseValidationError, LLMError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
