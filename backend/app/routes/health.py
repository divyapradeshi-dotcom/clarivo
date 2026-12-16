from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database.app_db import check_app_db
from app.database.business_db import check_business_db

router = APIRouter()


@router.get("/health")
def health_check() -> JSONResponse:
    """Report API and database connectivity status."""
    settings = get_settings()
    business_ok = check_business_db()
    app_ok = check_app_db()
    all_ok = business_ok and app_ok

    payload = {
        "status": "healthy" if all_ok else "unhealthy",
        "database": "connected" if all_ok else "disconnected",
        "application": settings.APP_NAME,
        "connections": {
            "business_db": "connected" if business_ok else "disconnected",
            "app_db": "connected" if app_ok else "disconnected",
        },
    }

    return JSONResponse(
        content=payload,
        status_code=status.HTTP_200_OK if all_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
    )
