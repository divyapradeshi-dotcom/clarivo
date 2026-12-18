from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.auth import get_current_user
from app.clarification.clarification_service import (
    ClarificationService,
    ClarificationSessionNotFoundError,
    EmptyClarificationInputError,
    InMemoryClarificationSessionStore,
)
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMError,
    LLMNetworkError,
    LLMRateLimitError,
    LLMResponseValidationError,
    LLMTimeoutError,
)
from app.schemas.clarification_models import (
    ClarificationAnalyzeRequest,
    ClarificationAnalyzeResponse,
    ClarificationResolveRequest,
    ClarificationResolveResponse,
)
from app.services.schema_extractor import SchemaExtractionError, SchemaNotFoundError

router = APIRouter(
    prefix="/api/clarification",
    tags=["clarification"],
    dependencies=[Depends(get_current_user)],
)


def get_clarification_session_store(request: Request) -> InMemoryClarificationSessionStore:
    """Return the per-application ClarificationSessionStore from app.state."""
    store = getattr(request.app.state, "clarification_store", None)
    if store is None:
        store = InMemoryClarificationSessionStore()
        request.app.state.clarification_store = store
    return store


def get_clarification_service(
    store: InMemoryClarificationSessionStore = Depends(get_clarification_session_store),
) -> ClarificationService:
    """FastAPI dependency returning a ClarificationService bound to app-scoped session store."""
    return ClarificationService(session_store=store)


def _map_service_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, EmptyClarificationInputError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    if isinstance(exc, ClarificationSessionNotFoundError):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    if isinstance(exc, SchemaNotFoundError):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    if isinstance(exc, SchemaExtractionError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    if isinstance(exc, LLMRateLimitError):
        return HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        )
    if isinstance(exc, LLMTimeoutError):
        return HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        )
    if isinstance(exc, (LLMConfigurationError, LLMAuthenticationError)):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=str(exc),
    )


@router.post("/analyze", response_model=ClarificationAnalyzeResponse)
def analyze_clarification(
    payload: ClarificationAnalyzeRequest,
    service: ClarificationService = Depends(get_clarification_service),
) -> ClarificationAnalyzeResponse:
    """Analyze a natural-language question for ambiguity and generate clarification options if needed."""
    try:
        return service.analyze(
            question=payload.question,
            schema_name=payload.schema_name,
            session_id=payload.session_id,
            business_definitions=payload.business_definitions,
        )
    except (
        EmptyClarificationInputError,
        SchemaNotFoundError,
        SchemaExtractionError,
        LLMError,
    ) as exc:
        raise _map_service_exception(exc) from exc


@router.post("/resolve", response_model=ClarificationResolveResponse)
def resolve_clarification(
    payload: ClarificationResolveRequest,
    service: ClarificationService = Depends(get_clarification_service),
) -> ClarificationResolveResponse:
    """Combine original question and user clarification answers into an unambiguous question."""
    try:
        return service.resolve(
            answers=payload.answers,
            original_question=payload.original_question,
            session_id=payload.session_id,
            context=payload.context,
        )
    except (
        EmptyClarificationInputError,
        ClarificationSessionNotFoundError,
        SchemaNotFoundError,
        SchemaExtractionError,
        LLMError,
    ) as exc:
        raise _map_service_exception(exc) from exc
