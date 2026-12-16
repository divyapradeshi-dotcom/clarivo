from collections.abc import Generator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.database.models import AppBase

settings = get_settings()

app_engine = create_engine(
    settings.app_database_url,
    pool_pre_ping=True,
)

AppSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=app_engine,
)


def get_app_db() -> Generator[Session, None, None]:
    """Yield a read-write SQLAlchemy session for the application database."""
    db = AppSessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_app_db() -> bool:
    """Verify read-write application database connectivity."""
    try:
        with app_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def init_app_tables(engine: Engine | None = None) -> None:
    """Create application tables in the `app` schema if they do not exist."""
    target = engine or app_engine
    AppBase.metadata.create_all(bind=target)
