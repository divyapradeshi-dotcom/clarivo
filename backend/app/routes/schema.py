from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import get_current_user
from app.schemas.schema_models import (
    DatabaseSchema,
    FormattedSchemaResponse,
    SchemaRefreshResponse,
)
from app.services.schema_cache import schema_cache
from app.services.schema_extractor import SchemaExtractionError, SchemaNotFoundError

router = APIRouter(
    prefix="/api/schema",
    tags=["schema"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=DatabaseSchema)
def get_schema(
    schema: str = Query(default="public", description="PostgreSQL schema name to inspect."),
) -> DatabaseSchema:
    """Return extracted PostgreSQL database schema metadata in JSON."""
    try:
        return schema_cache.get_schema(schema_name=schema)
    except SchemaNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SchemaExtractionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


@router.get("/formatted", response_model=FormattedSchemaResponse)
def get_formatted_schema(
    schema: str = Query(default="public", description="PostgreSQL schema name to format."),
) -> FormattedSchemaResponse:
    """Return LLM-friendly formatted schema text."""
    try:
        entry = schema_cache.get_formatted_schema(schema_name=schema)
    except SchemaNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SchemaExtractionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return FormattedSchemaResponse(
        database=entry.schema.database,
        schema_name=entry.schema.schema_name,
        extracted_at=entry.schema.extracted_at,
        formatted_schema=entry.formatted,
    )


@router.post("/refresh", response_model=SchemaRefreshResponse)
def refresh_schema(
    schema: str = Query(default="public", description="PostgreSQL schema name to refresh."),
) -> SchemaRefreshResponse:
    """Refresh cached schema metadata and formatted output from PostgreSQL."""
    try:
        entry = schema_cache.refresh(schema_name=schema)
    except SchemaNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SchemaExtractionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return SchemaRefreshResponse(
        status="refreshed",
        database=entry.schema.database,
        schema_name=entry.schema.schema_name,
        extracted_at=entry.schema.extracted_at,
        table_count=len(entry.schema.tables),
        relationship_count=len(entry.schema.relationships),
    )
