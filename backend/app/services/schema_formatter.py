from app.schemas.schema_models import ColumnInfo, DatabaseSchema, TableInfo


def _format_column_line(column: ColumnInfo) -> str:
    """Format a single column definition into an LLM-readable bullet line."""
    annotations: list[str] = []
    if column.is_primary_key:
        annotations.append("PRIMARY KEY")
    if column.is_foreign_key and column.foreign_key_target is not None:
        target = column.foreign_key_target
        annotations.append(f"FOREIGN KEY -> {target.table_name}.{target.column_name}")
    annotations.append("NULLABLE" if column.is_nullable else "NOT NULL")
    if column.default_value is not None:
        annotations.append(f"DEFAULT {column.default_value}")

    line = f"- {column.name}: {column.data_type} ({', '.join(annotations)})"
    if column.description:
        line = f"{line} -- {column.description}"
    return line


def _format_table_block(table: TableInfo) -> list[str]:
    """Format a table and its columns/constraints into readable lines."""
    lines = [f"TABLE: {table.table_name}"]
    if table.description:
        lines.append(f"DESCRIPTION: {table.description}")

    for column in table.columns:
        lines.append(_format_column_line(column))

    if len(table.primary_key) > 1:
        lines.append(f"PRIMARY KEY: ({', '.join(table.primary_key)})")

    for unique in table.unique_constraints:
        lines.append(f"UNIQUE ({', '.join(unique.columns)}) [{unique.constraint_name}]")

    for check in table.check_constraints:
        lines.append(f"CHECK ({check.definition}) [{check.constraint_name}]")

    non_pk_indexes = [idx for idx in table.indexes if not idx.is_primary]
    if non_pk_indexes:
        index_items = [
            f"{idx.index_name} ({', '.join(idx.columns)})"
            for idx in non_pk_indexes
        ]
        lines.append(f"INDEXES: {', '.join(index_items)}")

    return lines


def format_schema_for_llm(schema: DatabaseSchema) -> str:
    """Convert extracted DatabaseSchema metadata into LLM-friendly plain text."""
    lines: list[str] = [f"DATABASE: {schema.database} (SCHEMA: {schema.schema_name})", ""]

    if not schema.tables:
        lines.append("TABLES: (none)")
    else:
        for idx, table in enumerate(schema.tables):
            if idx > 0:
                lines.append("")
            lines.extend(_format_table_block(table))

    lines.append("")
    lines.append("RELATIONSHIPS:")
    if not schema.relationships:
        lines.append("- (none)")
    else:
        for rel in schema.relationships:
            if len(rel.from_columns) == 1 and len(rel.to_columns) == 1:
                from_expr = f"{rel.from_table}.{rel.from_columns[0]}"
                to_expr = f"{rel.to_table}.{rel.to_columns[0]}"
            else:
                from_expr = f"{rel.from_table}({', '.join(rel.from_columns)})"
                to_expr = f"{rel.to_table}({', '.join(rel.to_columns)})"
            lines.append(f"- {from_expr} -> {to_expr}")

    return "\n".join(lines)
