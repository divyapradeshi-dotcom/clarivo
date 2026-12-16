from datetime import datetime
from pydantic import BaseModel, Field


class ForeignKeyTarget(BaseModel):
    """Target table and column referenced by a foreign key column."""

    schema_name: str
    table_name: str
    column_name: str


class ColumnInfo(BaseModel):
    """Metadata for a single database table column."""

    name: str
    data_type: str
    is_nullable: bool
    default_value: str | None = None
    is_primary_key: bool = False
    is_foreign_key: bool = False
    foreign_key_target: ForeignKeyTarget | None = None
    description: str | None = None


class ForeignKeyInfo(BaseModel):
    """Foreign key constraint metadata."""

    constraint_name: str
    columns: list[str]
    referenced_schema: str
    referenced_table: str
    referenced_columns: list[str]


class UniqueConstraintInfo(BaseModel):
    """Unique constraint metadata."""

    constraint_name: str
    columns: list[str]


class CheckConstraintInfo(BaseModel):
    """Check constraint metadata."""

    constraint_name: str
    definition: str


class IndexInfo(BaseModel):
    """Index metadata for a table."""

    index_name: str
    columns: list[str]
    is_unique: bool
    is_primary: bool
    index_type: str
    definition: str


class TableInfo(BaseModel):
    """Complete metadata for a single database table."""

    schema_name: str
    table_name: str
    description: str | None = None
    columns: list[ColumnInfo] = Field(default_factory=list)
    primary_key: list[str] = Field(default_factory=list)
    foreign_keys: list[ForeignKeyInfo] = Field(default_factory=list)
    unique_constraints: list[UniqueConstraintInfo] = Field(default_factory=list)
    check_constraints: list[CheckConstraintInfo] = Field(default_factory=list)
    indexes: list[IndexInfo] = Field(default_factory=list)


class RelationshipInfo(BaseModel):
    """Directional foreign-key relationship between two tables."""

    constraint_name: str
    from_table: str
    from_columns: list[str]
    to_schema: str
    to_table: str
    to_columns: list[str]


class DatabaseSchema(BaseModel):
    """Extracted metadata for a PostgreSQL schema."""

    database: str
    schema_name: str
    extracted_at: datetime
    tables: list[TableInfo] = Field(default_factory=list)
    relationships: list[RelationshipInfo] = Field(default_factory=list)


class FormattedSchemaResponse(BaseModel):
    """LLM-friendly formatted schema response payload."""

    database: str
    schema_name: str
    extracted_at: datetime
    formatted_schema: str


class SchemaRefreshResponse(BaseModel):
    """Response payload for schema cache refresh."""

    status: str
    database: str
    schema_name: str
    extracted_at: datetime
    table_count: int
    relationship_count: int
