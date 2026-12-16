from __future__ import annotations

import re

from app.schemas.schema_models import DatabaseSchema
from app.schemas.sql_models import SQLGenerationResponse
from app.sql.allowlist import AllowlistPolicy, SQLAllowlist
from app.sql.sqlglot_validator import SQLGlotValidator

_SINGLE_QUOTED_STR_RE = re.compile(r"'(?:''|[^'])*'")
_LINE_COMMENT_RE = re.compile(r"--[^\n]*")
_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)

_DESTRUCTIVE_KEYWORD_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|"
    r"REPLACE|MERGE|CALL|EXECUTE|COPY|VACUUM|ANALYZE|DO)\b",
    re.IGNORECASE,
)

_CTE_NAME_RE = re.compile(
    r"(?:WITH|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+AS\s*\(",
    re.IGNORECASE,
)

_TABLE_REF_RE = re.compile(
    r"\b(?:FROM|JOIN)\s+(?:([a-zA-Z_][a-zA-Z0-9_]*)\.)?([a-zA-Z_][a-zA-Z0-9_]*)",
    re.IGNORECASE,
)


class SQLValidationError(ValueError):
    """Raised when generated SQL or its metadata fails schema or safety validation."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


def _strip_comments_and_strings(sql: str) -> str:
    """Remove SQL comments and single-quoted string literals for structural keyword checks."""
    cleaned = _BLOCK_COMMENT_RE.sub(" ", sql)
    cleaned = _LINE_COMMENT_RE.sub(" ", cleaned)
    cleaned = _SINGLE_QUOTED_STR_RE.sub("''", cleaned)
    return cleaned


class SQLResponseValidator:
    """Validates structured SQLGenerationResponse against schema and read-only safety rules."""

    def validate(self, response: SQLGenerationResponse, schema: DatabaseSchema) -> None:
        """
        Validate `response` against `schema` without executing any SQL.

        Raises `SQLValidationError` with concise feedback if any check fails.
        """
        if response.requires_clarification:
            return

        errors: list[str] = []
        raw_sql = (response.sql or "").strip()
        if not raw_sql:
            raise SQLValidationError(["Generated SQL must not be empty."])

        scrubbed = _strip_comments_and_strings(raw_sql).strip()
        if not scrubbed:
            raise SQLValidationError(["Generated SQL contains only comments or whitespace."])

        # 1. Reject multiple SQL statements (allow at most a single trailing semicolon)
        without_trailing_semi = scrubbed[:-1].strip() if scrubbed.endswith(";") else scrubbed
        if ";" in without_trailing_semi:
            errors.append("Multiple SQL statements are not allowed; return exactly one SELECT query.")

        # 2. Must be read-only SELECT / WITH ... SELECT
        upper_start = without_trailing_semi.lstrip().upper()
        if not (upper_start.startswith("SELECT") or upper_start.startswith("WITH")):
            errors.append("Generated SQL must be a read-only SELECT or WITH ... SELECT statement.")

        destructive_matches = _DESTRUCTIVE_KEYWORD_RE.findall(without_trailing_semi)
        if destructive_matches:
            unique_kw = sorted({kw.upper() for kw in destructive_matches})
            errors.append(
                f"Destructive or write SQL keywords are forbidden: {', '.join(unique_kw)}."
            )

        # 3. Build schema lookup
        schema_name_lower = schema.schema_name.lower()
        tables_by_lower: dict[str, str] = {t.table_name.lower(): t.table_name for t in schema.tables}
        columns_by_table_lower: dict[str, set[str]] = {
            t.table_name.lower(): {c.name.lower() for c in t.columns}
            for t in schema.tables
        }

        # 4. Validate tables_used
        validated_tables_lower: list[str] = []
        for tbl in response.tables_used:
            normalized = tbl.strip().lower()
            if "." in normalized:
                prefix, bare = normalized.split(".", 1)
                if prefix != schema_name_lower:
                    errors.append(f"Unknown table '{tbl}' (not in schema '{schema.schema_name}').")
                    continue
                normalized = bare
            if normalized not in tables_by_lower:
                errors.append(f"Unknown table '{tbl}' does not exist in schema '{schema.schema_name}'.")
            else:
                validated_tables_lower.append(normalized)

        # 5. Validate table references directly in SQL (excluding CTE aliases)
        cte_names = {m.lower() for m in _CTE_NAME_RE.findall(without_trailing_semi)}
        for prefix, tbl_ref in _TABLE_REF_RE.findall(without_trailing_semi):
            tbl_lower = tbl_ref.lower()
            if tbl_lower in cte_names:
                continue
            if prefix and prefix.lower() != schema_name_lower:
                errors.append(
                    f"SQL references unknown schema/table '{prefix}.{tbl_ref}'."
                )
                continue
            if tbl_lower not in tables_by_lower:
                errors.append(
                    f"SQL references unknown table '{tbl_ref}' not in schema '{schema.schema_name}'."
                )

        # 6. Validate columns_used
        candidate_tables = validated_tables_lower or list(tables_by_lower.keys())
        for col_ref in response.columns_used:
            col_clean = col_ref.strip()
            if not col_clean:
                continue
            parts = col_clean.split(".")
            if len(parts) == 2:
                tbl_part, col_part = parts[0].lower(), parts[1].lower()
                if tbl_part not in tables_by_lower:
                    errors.append(
                        f"Column '{col_ref}' references unknown table '{parts[0]}'."
                    )
                elif col_part not in columns_by_table_lower[tbl_part]:
                    errors.append(
                        f"Column '{col_part}' does not exist on table '{tables_by_lower[tbl_part]}'."
                    )
            elif len(parts) == 3:
                sch_part, tbl_part, col_part = parts[0].lower(), parts[1].lower(), parts[2].lower()
                if sch_part != schema_name_lower or tbl_part not in tables_by_lower:
                    errors.append(f"Column '{col_ref}' references unknown table.")
                elif col_part not in columns_by_table_lower[tbl_part]:
                    errors.append(
                        f"Column '{col_part}' does not exist on table '{tables_by_lower[tbl_part]}'."
                    )
            else:
                col_lower = col_clean.lower()
                if col_lower == "*":
                    continue
                if not any(col_lower in columns_by_table_lower[t] for t in candidate_tables):
                    errors.append(
                        f"Unknown column '{col_clean}' not found in referenced tables."
                    )

        if errors:
            raise SQLValidationError(errors)

        # 7. Independent AST & allowlist validation via SQLGlot (never rely solely on regexes)
        policy = AllowlistPolicy(allowed_schemas=frozenset({schema_name_lower}))
        allowlist = SQLAllowlist.from_database_schema(schema=schema, policy=policy)
        ast_result = SQLGlotValidator(allowlist=allowlist).validate(raw_sql)
        if not ast_result.is_valid:
            raise SQLValidationError(ast_result.errors)
