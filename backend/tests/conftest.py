import sys
import uuid
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.auth import ClerkUser, get_current_user  # noqa: E402
from app.database.app_db import get_app_db  # noqa: E402
from app.database.business_db import get_business_db  # noqa: E402
from app.main import app  # noqa: E402

TEST_USER = ClerkUser(
    user_id=uuid.UUID("00000000-0000-4000-8000-000000000001"),
    clerk_user_id="user_test_default",
    role="Member",
    session_id="session_test_default",
)


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Provide an authenticated FastAPI TestClient with lifespan startup/shutdown."""
    app.dependency_overrides[get_current_user] = lambda: TEST_USER
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture
def business_db() -> Generator[Session, None, None]:
    """Provide a read-only business database session."""
    yield from get_business_db()


@pytest.fixture
def app_db() -> Generator[Session, None, None]:
    """Provide a read-write application database session."""
    yield from get_app_db()


@pytest.fixture
def app_test_table(app_db: Session) -> Generator[str, None, None]:
    """Create and clean up an isolated test table in the app schema."""
    table_name = "app.pytest_write_check"
    app_db.execute(text(f"DROP TABLE IF EXISTS {table_name}"))
    app_db.execute(
        text(
            f"""
            CREATE TABLE {table_name} (
                id SERIAL PRIMARY KEY,
                name TEXT NOT NULL
            )
            """
        )
    )
    app_db.commit()
    try:
        yield table_name
    finally:
        app_db.rollback()
        app_db.execute(text(f"DROP TABLE IF EXISTS {table_name}"))
        app_db.commit()
