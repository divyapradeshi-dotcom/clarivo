from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from threading import RLock

from app.config import get_settings
from app.schemas.schema_models import DatabaseSchema
from app.services.schema_cache import SchemaCache, schema_cache

FORBIDDEN_SCHEMAS: frozenset[str] = frozenset(
    {
        "app",
        "pg_catalog",
        "information_schema",
        "pg_toast",
    }
)


def is_forbidden_schema(schema_name: str) -> bool:
    """Return True if schema_name is an internal Clarivo or PostgreSQL system schema."""
    lowered = schema_name.strip().lower()
    return (
        lowered in FORBIDDEN_SCHEMAS
        or lowered.startswith("pg_temp")
        or lowered.startswith("pg_toast_temp")
    )


@dataclass(frozen=True)
class AllowlistPolicy:
    """Configurable schema-, table-, and column-level allowlist permissions."""

    allowed_schemas: frozenset[str] | None = None
    allowed_tables: dict[str, frozenset[str]] | None = None
    denied_tables: dict[str, frozenset[str]] = field(default_factory=dict)
    allowed_columns: dict[str, dict[str, frozenset[str]]] | None = None
    denied_columns: dict[str, dict[str, frozenset[str]]] = field(default_factory=dict)

    @classmethod
    def from_settings(cls) -> "AllowlistPolicy":
        """Build default AllowlistPolicy from application settings."""
        settings = get_settings()
        schemas = frozenset(
            s.strip().lower()
            for s in settings.SQL_ALLOWED_SCHEMAS
            if s.strip() and not is_forbidden_schema(s)
        )
        return cls(allowed_schemas=schemas or frozenset({"public"}))


class SQLAllowlist:
    """Immutable allowlist of authorized schemas, tables, and columns derived from DatabaseSchema."""

    def __init__(
        self,
        *,
        default_schema: str,
        tables: dict[str, dict[str, frozenset[str]]],
        canonical_tables: dict[tuple[str, str], str] | None = None,
        canonical_columns: dict[tuple[str, str, str], str] | None = None,
        ordered_columns: dict[tuple[str, str], tuple[str, ...]] | None = None,
        restricted_tables: frozenset[tuple[str, str]] | None = None,
    ) -> None:
        self.default_schema = default_schema.strip().lower()
        self._tables = tables
        self.allowed_schemas: frozenset[str] = frozenset(tables.keys())
        self._canonical_tables = canonical_tables or {
            (sch, tbl): tbl for sch, tbl_map in tables.items() for tbl in tbl_map
        }
        self._canonical_columns = canonical_columns or {
            (sch, tbl, col): col
            for sch, tbl_map in tables.items()
            for tbl, cols in tbl_map.items()
            for col in cols
        }
        self._ordered_columns = ordered_columns or {
            (sch, tbl): tuple(sorted(cols))
            for sch, tbl_map in tables.items()
            for tbl, cols in tbl_map.items()
        }
        self._restricted_tables = restricted_tables or frozenset()

    @classmethod
    def from_database_schema(
        cls,
        schema: DatabaseSchema,
        policy: AllowlistPolicy | None = None,
    ) -> "SQLAllowlist":
        """Build a SQLAllowlist from a single extracted DatabaseSchema."""
        return cls.from_database_schemas(
            [schema],
            default_schema=schema.schema_name,
            policy=policy,
        )

    @classmethod
    def from_database_schemas(
        cls,
        schemas: Iterable[DatabaseSchema],
        default_schema: str = "public",
        policy: AllowlistPolicy | None = None,
    ) -> "SQLAllowlist":
        """Build a SQLAllowlist from one or more extracted DatabaseSchema objects."""
        effective_policy = policy or AllowlistPolicy.from_settings()
        tables: dict[str, dict[str, frozenset[str]]] = {}
        canonical_tables: dict[tuple[str, str], str] = {}
        canonical_columns: dict[tuple[str, str, str], str] = {}
        ordered_columns: dict[tuple[str, str], tuple[str, ...]] = {}
        restricted_tables: set[tuple[str, str]] = set()

        for db_schema in schemas:
            sch_lower = db_schema.schema_name.strip().lower()
            if is_forbidden_schema(sch_lower):
                continue
            if (
                effective_policy.allowed_schemas is not None
                and sch_lower not in effective_policy.allowed_schemas
            ):
                continue

            allowed_tbls_for_schema = (
                {t.lower() for t in effective_policy.allowed_tables.get(sch_lower, frozenset())}
                if effective_policy.allowed_tables is not None
                and sch_lower in effective_policy.allowed_tables
                else None
            )
            denied_tbls_for_schema = {
                t.lower() for t in effective_policy.denied_tables.get(sch_lower, frozenset())
            }
            allowed_cols_by_tbl = (
                effective_policy.allowed_columns.get(sch_lower)
                if effective_policy.allowed_columns is not None
                else None
            )
            denied_cols_by_tbl = effective_policy.denied_columns.get(sch_lower, {})

            schema_tables: dict[str, frozenset[str]] = {}
            for table_info in db_schema.tables:
                tbl_lower = table_info.table_name.strip().lower()
                if tbl_lower in denied_tbls_for_schema:
                    continue
                if allowed_tbls_for_schema is not None and tbl_lower not in allowed_tbls_for_schema:
                    continue

                allowed_cols_set: set[str] | None = None
                if allowed_cols_by_tbl is not None and tbl_lower in allowed_cols_by_tbl:
                    allowed_cols_set = {c.lower() for c in allowed_cols_by_tbl[tbl_lower]}

                denied_cols_set = {
                    c.lower() for c in denied_cols_by_tbl.get(tbl_lower, frozenset())
                }

                permitted_cols: set[str] = set()
                ordered_permitted: list[str] = []
                for col_info in table_info.columns:
                    col_lower = col_info.name.strip().lower()
                    if col_lower in denied_cols_set:
                        continue
                    if allowed_cols_set is not None and col_lower not in allowed_cols_set:
                        continue
                    permitted_cols.add(col_lower)
                    ordered_permitted.append(col_info.name)
                    canonical_columns[(sch_lower, tbl_lower, col_lower)] = col_info.name

                if len(permitted_cols) < len(table_info.columns):
                    restricted_tables.add((sch_lower, tbl_lower))

                schema_tables[tbl_lower] = frozenset(permitted_cols)
                canonical_tables[(sch_lower, tbl_lower)] = table_info.table_name
                ordered_columns[(sch_lower, tbl_lower)] = tuple(ordered_permitted)

            tables[sch_lower] = schema_tables

        return cls(
            default_schema=default_schema,
            tables=tables,
            canonical_tables=canonical_tables,
            canonical_columns=canonical_columns,
            ordered_columns=ordered_columns,
            restricted_tables=frozenset(restricted_tables),
        )

    def is_schema_allowed(self, schema_name: str) -> bool:
        """Return True if schema_name is permitted by this allowlist."""
        lowered = schema_name.strip().lower()
        if is_forbidden_schema(lowered):
            return False
        return lowered in self._tables

    def resolve_table(
        self,
        table_name: str,
        schema_name: str | None = None,
    ) -> tuple[str, str] | None:
        """Resolve (schema_lower, table_lower) if the table is allowed, otherwise None."""
        target_schema = (schema_name or self.default_schema).strip().lower()
        if is_forbidden_schema(target_schema):
            return None
        schema_tables = self._tables.get(target_schema)
        if schema_tables is None:
            return None
        tbl_lower = table_name.strip().lower()
        if tbl_lower not in schema_tables:
            return None
        return (target_schema, tbl_lower)

    def is_table_allowed(self, table_name: str, schema_name: str | None = None) -> bool:
        """Return True if the table is allowed in the target (or default) schema."""
        return self.resolve_table(table_name=table_name, schema_name=schema_name) is not None

    def get_allowed_columns(
        self,
        table_name: str,
        schema_name: str | None = None,
    ) -> frozenset[str]:
        """Return allowed lowercase column names for an allowed table, or empty set."""
        resolved = self.resolve_table(table_name=table_name, schema_name=schema_name)
        if resolved is None:
            return frozenset()
        return self._tables[resolved[0]][resolved[1]]

    def get_ordered_allowed_columns(
        self,
        table_name: str,
        schema_name: str | None = None,
    ) -> tuple[str, ...]:
        """Return allowed column names in schema definition order (canonical case)."""
        resolved = self.resolve_table(table_name=table_name, schema_name=schema_name)
        if resolved is None:
            return ()
        return self._ordered_columns.get(resolved, ())

    def has_column_restrictions(
        self,
        table_name: str,
        schema_name: str | None = None,
    ) -> bool:
        """Return True if the table has column-level restrictions excluding one or more columns."""
        resolved = self.resolve_table(table_name=table_name, schema_name=schema_name)
        if resolved is None:
            return False
        return resolved in self._restricted_tables

    def is_column_allowed(
        self,
        table_name: str,
        column_name: str,
        schema_name: str | None = None,
    ) -> bool:
        """Return True if column_name is permitted on the given table."""
        cols = self.get_allowed_columns(table_name=table_name, schema_name=schema_name)
        return column_name.strip().lower() in cols

    def canonical_table_name(self, schema_lower: str, table_lower: str) -> str:
        """Return original-case table name if known."""
        return self._canonical_tables.get((schema_lower, table_lower), table_lower)

    def canonical_column_name(
        self,
        schema_lower: str,
        table_lower: str,
        column_lower: str,
    ) -> str:
        """Return original-case column name if known."""
        return self._canonical_columns.get(
            (schema_lower, table_lower, column_lower),
            column_lower,
        )

    def list_tables(self, schema_name: str | None = None) -> list[str]:
        """Return sorted allowed table names for a schema."""
        target_schema = (schema_name or self.default_schema).strip().lower()
        schema_tables = self._tables.get(target_schema, {})
        return sorted(self.canonical_table_name(target_schema, tbl) for tbl in schema_tables)


class AllowlistManager:
    """Thread-safe manager that builds and refreshes SQLAllowlist from SchemaCache."""

    def __init__(
        self,
        cache: SchemaCache | None = None,
        policy: AllowlistPolicy | None = None,
    ) -> None:
        self._cache = cache or schema_cache
        self._policy = policy
        self._allowlists: dict[str, SQLAllowlist] = {}
        self._lock = RLock()

    def _effective_policy(self) -> AllowlistPolicy:
        return self._policy or AllowlistPolicy.from_settings()

    def get_allowlist(self, schema_name: str = "public") -> SQLAllowlist:
        """Return cached SQLAllowlist for schema_name, building it on cache miss."""
        normalized = schema_name.strip().lower()
        with self._lock:
            cached = self._allowlists.get(normalized)
            if cached is not None:
                return cached
            schema = self._cache.get_schema(schema_name=normalized)
            allowlist = SQLAllowlist.from_database_schema(
                schema=schema,
                policy=self._effective_policy(),
            )
            self._allowlists[normalized] = allowlist
            return allowlist

    def refresh(self, schema_name: str = "public") -> SQLAllowlist:
        """Refresh underlying database schema and rebuild the SQLAllowlist."""
        normalized = schema_name.strip().lower()
        with self._lock:
            entry = self._cache.refresh(schema_name=normalized)
            allowlist = SQLAllowlist.from_database_schema(
                schema=entry.schema,
                policy=self._effective_policy(),
            )
            self._allowlists[normalized] = allowlist
            return allowlist

    def update_policy(self, policy: AllowlistPolicy | None) -> None:
        """Update the active AllowlistPolicy and clear cached allowlists."""
        with self._lock:
            self._policy = policy
            self._allowlists.clear()

    def clear(self) -> None:
        """Clear cached allowlists without touching SchemaCache."""
        with self._lock:
            self._allowlists.clear()


allowlist_manager = AllowlistManager()

