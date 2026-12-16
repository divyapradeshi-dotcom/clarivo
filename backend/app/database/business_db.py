from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

settings = get_settings()

business_engine = create_engine(
    settings.business_database_url,
    pool_pre_ping=True,
)

BusinessSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=business_engine,
)


def get_business_db() -> Generator[Session, None, None]:
    """Yield a read-only SQLAlchemy session for the business database."""
    db = BusinessSessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_business_db() -> bool:
    """Verify read-only business database connectivity."""
    try:
        with business_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
