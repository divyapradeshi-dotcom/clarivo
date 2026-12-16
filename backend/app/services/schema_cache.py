from dataclasses import dataclass
from threading import RLock

from sqlalchemy.engine import Engine

from app.config import get_settings
from app.database.business_db import business_engine
from app.schemas.schema_models import DatabaseSchema
from app.services.schema_extractor import extract_database_schema
from app.services.schema_formatter import format_schema_for_llm


@dataclass(frozen=True)
class CachedSchemaEntry:
    """Cached raw and LLM-formatted schema for a specific PostgreSQL schema."""

    schema: DatabaseSchema
    formatted: str


class SchemaCache:
    """Thread-safe in-memory cache for extracted and formatted database schemas."""

    def __init__(self, engine: Engine | None = None, database_name: str | None = None) -> None:
        settings = get_settings()
        self._engine = engine or business_engine
        self._database_name = database_name or settings.POSTGRES_DB
        self._entries: dict[str, CachedSchemaEntry] = {}
        self._lock = RLock()

    def get_entry(self, schema_name: str = "public") -> CachedSchemaEntry:
        """Return cached schema entry, extracting and formatting on cache miss."""
        normalized = schema_name.strip()
        with self._lock:
            entry = self._entries.get(normalized)
            if entry is not None:
                return entry
            return self.refresh(normalized)

    def get_schema(self, schema_name: str = "public") -> DatabaseSchema:
        """Return cached structured DatabaseSchema metadata."""
        return self.get_entry(schema_name).schema

    def get_formatted_schema(self, schema_name: str = "public") -> CachedSchemaEntry:
        """Return cached entry containing both metadata and LLM-formatted text."""
        return self.get_entry(schema_name)

    def refresh(self, schema_name: str = "public") -> CachedSchemaEntry:
        """Re-extract schema from PostgreSQL, regenerate formatted text, and update cache."""
        normalized = schema_name.strip()
        extracted = extract_database_schema(
            engine=self._engine,
            database_name=self._database_name,
            schema_name=normalized,
        )
        formatted = format_schema_for_llm(extracted)
        entry = CachedSchemaEntry(schema=extracted, formatted=formatted)
        with self._lock:
            self._entries[normalized] = entry
        return entry

    def clear(self) -> None:
        """Clear all cached schema entries."""
        with self._lock:
            self._entries.clear()


schema_cache = SchemaCache()
