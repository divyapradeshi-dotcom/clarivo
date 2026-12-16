from __future__ import annotations

from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp
from sqlglot.dialects.postgres import Postgres
from sqlglot.errors import ParseError

from app.schemas.sql_models import SQLValidationResult
from app.sql.allowlist import SQLAllowlist, is_forbidden_schema

# Root AST types allowed for read-only analytical queries.
_ALLOWED_QUERY_TYPES = (exp.Select, exp.Union, exp.Intersect, exp.Except)


class _SQLAlchemyPostgresGenerator(Postgres.Generator):
    """Postgres SQL generator that preserves named :param placeholders for SQLAlchemy."""

    def placeholder_sql(self, expression: exp.Placeholder) -> str:
        if expression.this:
            return f":{expression.name}"
        return super().placeholder_sql(expression)


_POSTGRES_GENERATOR = _SQLAlchemyPostgresGenerator()

# Forbidden AST node types that must never appear anywhere in the query tree.
_FORBIDDEN_NODE_TYPES: tuple[type[exp.Expression], ...] = tuple(
    node_cls
    for node_name in (
        "Insert",
        "Update",
        "Delete",
        "Drop",
        "Alter",
        "Create",
        "Command",
        "Copy",
        "Into",
        "Lock",
        "Merge",
        "TruncateTable",
        "Truncate",
        "Grant",
        "Revoke",
        "Commit",
        "Rollback",
        "Transaction",
        "Set",
        "Execute",
        "Explain",
        "Show",
        "Use",
        "LoadData",
        "Cache",
        "Analyze",
        "Vacuum",
    )
    if (node_cls := getattr(exp, node_name, None)) is not None
)

# Special AST nodes representing PostgreSQL identity/environment inspection.
_FORBIDDEN_INFO_NODES: tuple[type[exp.Expression], ...] = tuple(
    node_cls
    for node_name in (
        "CurrentUser",
        "SessionUser",
        "CurrentDatabase",
        "CurrentSchema",
        "CurrentVersion",
    )
    if (node_cls := getattr(exp, node_name, None)) is not None
)

# Dangerous or system-level PostgreSQL functions (lowercase).
DANGEROUS_FUNCTIONS: frozenset[str] = frozenset(
    {
        "dblink",
        "dblink_exec",
        "dblink_connect",
        "dblink_connect_u",
        "dblink_disconnect",
        "dblink_send_query",
        "dblink_get_result",
        "dblink_open",
        "dblink_fetch",
        "dblink_close",
        "lo_import",
        "lo_export",
        "lo_unlink",
        "lo_create",
        "lo_open",
        "lo_write",
        "lo_read",
        "lo_from_bytea",
        "lo_get",
        "set_config",
        "current_setting",
        "query_to_xml",
        "query_to_xmlschema",
        "query_to_xml_and_xmlschema",
        "table_to_xml",
        "cursor_to_xml",
        "database_to_xml",
        "schema_to_xml",
        "xmlparse",
        "inet_server_addr",
        "inet_server_port",
        "inet_client_addr",
        "inet_client_port",
        "version",
        "current_version",
        "current_database",
        "current_schema",
        "current_schemas",
        "current_user",
        "session_user",
        "system_user",
        "user",
        "txid_current",
        "brin_summarize_new_values",
        "gin_clean_pending_list",
    }
)


@dataclass
class _SourceColumns:
    """Represents a table, CTE, or subquery in a query scope."""

    kind: str  # "table" | "cte" | "subquery"
    schema_name: str | None = None
    table_name: str | None = None
    qualifier: str | None = None
    known_columns: frozenset[str] | None = None  # None means dynamic/wildcard-unknown
    ordered_columns: tuple[str, ...] | None = None
    has_column_restrictions: bool = False


@dataclass
class _QueryScope:
    """Lexical scope for CTEs, FROM/JOIN sources, and outer correlated sources."""

    ctes: dict[str, _SourceColumns] = field(default_factory=dict)
    sources: dict[str, _SourceColumns] = field(default_factory=dict)
    parent: "_QueryScope | None" = None

    def lookup_cte(self, name: str) -> _SourceColumns | None:
        key = name.lower()
        if key in self.ctes:
            return self.ctes[key]
        if self.parent is not None:
            return self.parent.lookup_cte(key)
        return None

    def lookup_source(self, name: str) -> _SourceColumns | None:
        key = name.lower()
        if key in self.sources:
            return self.sources[key]
        if self.parent is not None:
            return self.parent.lookup_source(key)
        return None

    def all_local_sources(self) -> list[_SourceColumns]:
        return list(self.sources.values())

    def all_visible_sources(self) -> list[_SourceColumns]:
        items = list(self.sources.values())
        if self.parent is not None:
            items.extend(self.parent.all_visible_sources())
        return items


class SQLGlotValidator:
    """AST-based PostgreSQL SQL validator using SQLGlot and SQLAllowlist."""

    def __init__(self, allowlist: SQLAllowlist) -> None:
        self._allowlist = allowlist

    def validate(self, sql: str) -> SQLValidationResult:
        """
        Parse and validate `sql` against PostgreSQL read-only rules and `self._allowlist`.

        Never raises on invalid SQL; returns structured `SQLValidationResult`.
        """
        raw_sql = (sql or "").strip()
        if not raw_sql:
            return SQLValidationResult(
                is_valid=False,
                normalized_sql=None,
                errors=["SQL query must not be empty."],
            )

        try:
            parsed = sqlglot.parse(raw_sql, read="postgres")
        except ParseError as exc:
            return SQLValidationResult(
                is_valid=False,
                normalized_sql=None,
                errors=[f"Malformed SQL syntax: {exc}"],
            )

        if not parsed or any(stmt is None for stmt in parsed):
            if len(parsed) > 1:
                return SQLValidationResult(
                    is_valid=False,
                    normalized_sql=None,
                    errors=["Multiple SQL statements are not allowed; provide exactly one SELECT query."],
                )
            return SQLValidationResult(
                is_valid=False,
                normalized_sql=None,
                errors=["SQL contains no executable statement (comments or empty input only)."],
            )

        if len(parsed) != 1:
            return SQLValidationResult(
                is_valid=False,
                normalized_sql=None,
                errors=["Multiple SQL statements are not allowed; provide exactly one SELECT query."],
            )

        root = parsed[0]
        if not isinstance(root, _ALLOWED_QUERY_TYPES):
            stmt_name = type(root).__name__.upper()
            return SQLValidationResult(
                is_valid=False,
                normalized_sql=None,
                errors=[
                    f"Statement type '{stmt_name}' is not allowed. Only read-only SELECT queries are permitted."
                ],
            )

        errors: list[str] = []
        tables_used: list[str] = []
        columns_used: list[str] = []
        seen_tables: set[str] = set()
        seen_columns: set[str] = set()

        # 1. Global AST safety scan for forbidden nodes and dangerous functions.
        self._scan_forbidden_nodes_and_functions(root, errors)

        # 2. Scope-aware validation of CTEs, tables, joins, subqueries, and columns.
        root_scope = _QueryScope()
        self._validate_query_expr(
            expr=root,
            scope=root_scope,
            errors=errors,
            tables_used=tables_used,
            seen_tables=seen_tables,
            columns_used=columns_used,
            seen_columns=seen_columns,
        )

        if errors:
            # Deduplicate errors while preserving order.
            deduped_errors = list(dict.fromkeys(errors))
            return SQLValidationResult(
                is_valid=False,
                normalized_sql=None,
                errors=deduped_errors,
                tables_used=tables_used,
                columns_used=columns_used,
            )

        normalized_sql = _POSTGRES_GENERATOR.sql(root)
        return SQLValidationResult(
            is_valid=True,
            normalized_sql=normalized_sql,
            errors=[],
            tables_used=tables_used,
            columns_used=columns_used,
        )

    def _scan_forbidden_nodes_and_functions(
        self,
        root: exp.Expression,
        errors: list[str],
    ) -> None:
        for node in root.walk():
            if _FORBIDDEN_NODE_TYPES and isinstance(node, _FORBIDDEN_NODE_TYPES):
                node_name = type(node).__name__.upper()
                if isinstance(node, exp.Into):
                    errors.append("SELECT ... INTO is not allowed.")
                elif isinstance(node, exp.Lock):
                    errors.append("Row locking clauses (FOR UPDATE / FOR SHARE) are not allowed.")
                else:
                    errors.append(
                        f"Unauthorized SQL operation '{node_name}' is not allowed in read-only queries."
                    )

            if _FORBIDDEN_INFO_NODES and isinstance(node, _FORBIDDEN_INFO_NODES):
                errors.append(
                    f"System information expression '{type(node).__name__}' is not allowed."
                )

            if isinstance(node, exp.Func):
                func_name = self._extract_function_name(node)
                if func_name:
                    lowered = func_name.lower()
                    if lowered.startswith("pg_") or lowered in DANGEROUS_FUNCTIONS:
                        errors.append(
                            f"Function '{func_name}' is blocked for security reasons."
                        )

    @staticmethod
    def _extract_function_name(node: exp.Func) -> str:
        if isinstance(node, exp.Anonymous):
            return str(node.this or "")
        sql_name = getattr(node, "sql_name", None)
        if callable(sql_name):
            name = sql_name()
            if isinstance(name, str):
                return name
        return type(node).__name__

    def _validate_query_expr(
        self,
        expr: exp.Expression,
        scope: _QueryScope,
        errors: list[str],
        tables_used: list[str],
        seen_tables: set[str],
        columns_used: list[str],
        seen_columns: set[str],
    ) -> frozenset[str] | None:
        """Validate a Select / SetOperation / Subquery and return its output column names."""
        if isinstance(expr, exp.Subquery):
            inner = expr.this
            return self._validate_query_expr(
                expr=inner,
                scope=scope,
                errors=errors,
                tables_used=tables_used,
                seen_tables=seen_tables,
                columns_used=columns_used,
                seen_columns=seen_columns,
            )

        if isinstance(expr, (exp.Union, exp.Intersect, exp.Except)):
            branch_scope = _QueryScope(parent=scope)
            self._register_with_ctes(expr, branch_scope, errors, tables_used, seen_tables, columns_used, seen_columns)
            left_cols = self._validate_query_expr(
                expr=expr.left,
                scope=branch_scope,
                errors=errors,
                tables_used=tables_used,
                seen_tables=seen_tables,
                columns_used=columns_used,
                seen_columns=seen_columns,
            )
            self._validate_query_expr(
                expr=expr.right,
                scope=branch_scope,
                errors=errors,
                tables_used=tables_used,
                seen_tables=seen_tables,
                columns_used=columns_used,
                seen_columns=seen_columns,
            )
            return left_cols

        if isinstance(expr, exp.Select):
            return self._validate_select(
                select=expr,
                parent_scope=scope,
                errors=errors,
                tables_used=tables_used,
                seen_tables=seen_tables,
                columns_used=columns_used,
                seen_columns=seen_columns,
            )

        errors.append(f"Unsupported query expression '{type(expr).__name__}'.")
        return None

    def _register_with_ctes(
        self,
        expr: exp.Expression,
        scope: _QueryScope,
        errors: list[str],
        tables_used: list[str],
        seen_tables: set[str],
        columns_used: list[str],
        seen_columns: set[str],
    ) -> None:
        with_clause = expr.args.get("with_")
        if not isinstance(with_clause, exp.With):
            return

        for cte in with_clause.expressions:
            if not isinstance(cte, exp.CTE):
                continue
            cte_name = cte.alias_or_name
            if not cte_name:
                continue
            cte_key = cte_name.lower()

            # Pre-register CTE for recursive CTE support, then refine with output columns.
            explicit_cols = [
                c.name.lower()
                for c in (cte.args.get("alias") and cte.args["alias"].columns or [])
                if c.name
            ]
            if explicit_cols:
                scope.ctes[cte_key] = _SourceColumns(
                    kind="cte",
                    qualifier=cte_name,
                    known_columns=frozenset(explicit_cols),
                    ordered_columns=tuple(explicit_cols),
                )
            else:
                scope.ctes[cte_key] = _SourceColumns(
                    kind="cte",
                    qualifier=cte_name,
                    known_columns=None,
                    ordered_columns=None,
                )

            cte_cols = self._validate_query_expr(
                expr=cte.this,
                scope=scope,
                errors=errors,
                tables_used=tables_used,
                seen_tables=seen_tables,
                columns_used=columns_used,
                seen_columns=seen_columns,
            )
            if explicit_cols:
                scope.ctes[cte_key] = _SourceColumns(
                    kind="cte",
                    qualifier=cte_name,
                    known_columns=frozenset(explicit_cols),
                    ordered_columns=tuple(explicit_cols),
                )
            else:
                scope.ctes[cte_key] = _SourceColumns(
                    kind="cte",
                    qualifier=cte_name,
                    known_columns=frozenset(c.lower() for c in cte_cols) if cte_cols is not None else None,
                    ordered_columns=cte_cols,
                )

    def _validate_select(
        self,
        select: exp.Select,
        parent_scope: _QueryScope,
        errors: list[str],
        tables_used: list[str],
        seen_tables: set[str],
        columns_used: list[str],
        seen_columns: set[str],
    ) -> frozenset[str] | None:
        local_scope = _QueryScope(parent=parent_scope)

        # 1. Process WITH CTEs attached to this SELECT.
        self._register_with_ctes(
            select,
            local_scope,
            errors,
            tables_used,
            seen_tables,
            columns_used,
            seen_columns,
        )

        # 2. Process FROM and JOIN sources.
        from_clause = select.args.get("from_")
        if isinstance(from_clause, exp.From) and from_clause.this is not None:
            self._register_from_source(
                source_expr=from_clause.this,
                scope=local_scope,
                errors=errors,
                tables_used=tables_used,
                seen_tables=seen_tables,
                columns_used=columns_used,
                seen_columns=seen_columns,
            )

        for join in select.args.get("joins") or []:
            if isinstance(join, exp.Join) and join.this is not None:
                self._register_from_source(
                    source_expr=join.this,
                    scope=local_scope,
                    errors=errors,
                    tables_used=tables_used,
                    seen_tables=seen_tables,
                    columns_used=columns_used,
                    seen_columns=seen_columns,
                )

        # 3. Safely expand wildcards (* / alias.*) for sources with column restrictions.
        self._expand_select_wildcards(
            select=select,
            scope=local_scope,
            errors=errors,
            columns_used=columns_used,
            seen_columns=seen_columns,
        )

        # 4. Validate nested subqueries inside WHERE / ON / SELECT / HAVING / etc.
        #    while avoiding re-entering CTEs, FROM, and JOINs already handled above.
        self._validate_expressions_in_select(
            select=select,
            scope=local_scope,
            errors=errors,
            tables_used=tables_used,
            seen_tables=seen_tables,
            columns_used=columns_used,
            seen_columns=seen_columns,
        )

        # 5. Infer output columns of this SELECT for outer CTE/subquery consumers.
        return self._infer_select_output_columns(select, local_scope)

    def _register_from_source(
        self,
        source_expr: exp.Expression,
        scope: _QueryScope,
        errors: list[str],
        tables_used: list[str],
        seen_tables: set[str],
        columns_used: list[str],
        seen_columns: set[str],
    ) -> None:
        if isinstance(source_expr, exp.Table):
            if source_expr.catalog:
                errors.append(
                    f"Cross-database reference '{source_expr.catalog}.{source_expr.db}.{source_expr.name}' is not allowed."
                )
                return

            table_name = source_expr.name
            schema_name = source_expr.db or None
            alias_name = (source_expr.alias_or_name or table_name).lower()

            # If schema is not explicitly qualified, check if it's a CTE in scope.
            if schema_name is None:
                cte_source = scope.lookup_cte(table_name)
                if cte_source is not None:
                    scope.sources[alias_name] = _SourceColumns(
                        kind=cte_source.kind,
                        qualifier=source_expr.alias_or_name or table_name,
                        known_columns=cte_source.known_columns,
                        ordered_columns=cte_source.ordered_columns,
                        has_column_restrictions=cte_source.has_column_restrictions,
                    )
                    return

            # Validate against allowlist.
            if schema_name is not None and is_forbidden_schema(schema_name):
                errors.append(
                    f"Access to restricted schema '{schema_name}' is not allowed."
                )
                return

            resolved = self._allowlist.resolve_table(table_name=table_name, schema_name=schema_name)
            if resolved is None:
                qualified = f"{schema_name}.{table_name}" if schema_name else table_name
                if schema_name and not self._allowlist.is_schema_allowed(schema_name):
                    errors.append(
                        f"Schema '{schema_name}' is not in the allowed schemas list."
                    )
                else:
                    errors.append(
                        f"Table '{qualified}' is unknown or not permitted by the allowlist."
                    )
                return

            sch_lower, tbl_lower = resolved
            canonical_tbl = self._allowlist.canonical_table_name(sch_lower, tbl_lower)
            if canonical_tbl not in seen_tables:
                seen_tables.add(canonical_tbl)
                tables_used.append(canonical_tbl)

            allowed_cols = self._allowlist.get_allowed_columns(tbl_lower, sch_lower)
            ordered_cols = self._allowlist.get_ordered_allowed_columns(tbl_lower, sch_lower)
            has_restrictions = self._allowlist.has_column_restrictions(tbl_lower, sch_lower)
            scope.sources[alias_name] = _SourceColumns(
                kind="table",
                schema_name=sch_lower,
                table_name=tbl_lower,
                qualifier=source_expr.alias_or_name or canonical_tbl,
                known_columns=allowed_cols,
                ordered_columns=ordered_cols,
                has_column_restrictions=has_restrictions,
            )
            return

        if isinstance(source_expr, exp.Subquery):
            alias_name = (source_expr.alias or "").lower()
            sub_cols = self._validate_query_expr(
                expr=source_expr.this,
                scope=scope,
                errors=errors,
                tables_used=tables_used,
                seen_tables=seen_tables,
                columns_used=columns_used,
                seen_columns=seen_columns,
            )
            if alias_name:
                scope.sources[alias_name] = _SourceColumns(
                    kind="subquery",
                    qualifier=source_expr.alias,
                    known_columns=frozenset(c.lower() for c in sub_cols) if sub_cols is not None else None,
                    ordered_columns=sub_cols,
                )
            return

        if isinstance(source_expr, exp.TableAlias):
            # Handled via parent Table/Subquery; ignore standalone alias node.
            return

        # Any other FROM source (e.g., UNNEST, generate_series, etc.)
        # Check for subqueries or column references inside it.
        self._validate_scalar_subtree(
            node=source_expr,
            scope=scope,
            select_aliases=frozenset(),
            errors=errors,
            tables_used=tables_used,
            seen_tables=seen_tables,
            columns_used=columns_used,
            seen_columns=seen_columns,
        )

    def _expand_select_wildcards(
        self,
        *,
        select: exp.Select,
        scope: _QueryScope,
        errors: list[str],
        columns_used: list[str],
        seen_columns: set[str],
    ) -> None:
        """
        Safely expand `SELECT *` and `SELECT alias.*` into explicit allowed columns
        whenever any target source has column-level restrictions.
        """
        local_sources = scope.all_local_sources()
        any_restricted = any(src.has_column_restrictions for src in local_sources)
        new_expressions: list[exp.Expression] = []
        changed = False

        for proj in select.expressions:
            if isinstance(proj, exp.Star):
                if not any_restricted:
                    new_expressions.append(proj)
                    continue

                if not local_sources:
                    errors.append("Wildcard '*' is not allowed without a valid table in FROM.")
                    new_expressions.append(proj)
                    continue

                expanded_for_star: list[exp.Expression] = []
                failed = False
                for src in local_sources:
                    if src.ordered_columns is None:
                        errors.append(
                            f"Wildcard '*' cannot be safely expanded for '{src.qualifier or src.table_name or 'source'}'."
                        )
                        failed = True
                        break
                    if len(src.ordered_columns) == 0:
                        errors.append(
                            f"Wildcard '*' is not allowed because '{src.qualifier or src.table_name}' has no permitted columns."
                        )
                        failed = True
                        break
                    for col_name in src.ordered_columns:
                        expanded_for_star.append(exp.column(col_name, table=src.qualifier))
                        self._record_table_column(src, col_name, columns_used, seen_columns)

                if failed:
                    new_expressions.append(proj)
                else:
                    new_expressions.extend(expanded_for_star)
                    changed = True
                continue

            if isinstance(proj, exp.Column) and isinstance(proj.this, exp.Star) and proj.table:
                src = scope.lookup_source(proj.table.lower())
                if src is None or not src.has_column_restrictions:
                    new_expressions.append(proj)
                    continue

                if src.ordered_columns is None:
                    errors.append(
                        f"Wildcard '{proj.table}.*' cannot be safely expanded."
                    )
                    new_expressions.append(proj)
                    continue

                if len(src.ordered_columns) == 0:
                    errors.append(
                        f"Wildcard '{proj.table}.*' is not allowed because '{src.table_name or proj.table}' has no permitted columns."
                    )
                    new_expressions.append(proj)
                    continue

                for col_name in src.ordered_columns:
                    new_expressions.append(exp.column(col_name, table=proj.table))
                    self._record_table_column(src, col_name, columns_used, seen_columns)
                changed = True
                continue

            new_expressions.append(proj)

        if changed:
            select.set("expressions", new_expressions)

    def _record_table_column(
        self,
        src: _SourceColumns,
        col_name: str,
        columns_used: list[str],
        seen_columns: set[str],
    ) -> None:
        if src.kind == "table" and src.schema_name and src.table_name:
            canonical_tbl = self._allowlist.canonical_table_name(src.schema_name, src.table_name)
            canonical_col = self._allowlist.canonical_column_name(
                src.schema_name, src.table_name, col_name.lower()
            )
            ref = f"{canonical_tbl}.{canonical_col}"
            if ref not in seen_columns:
                seen_columns.add(ref)
                columns_used.append(ref)

    def _collect_select_aliases(self, select: exp.Select) -> frozenset[str]:
        aliases: set[str] = set()
        for proj in select.expressions:
            if isinstance(proj, exp.Alias) and proj.alias:
                aliases.add(proj.alias.lower())
        return frozenset(aliases)

    def _validate_expressions_in_select(
        self,
        select: exp.Select,
        scope: _QueryScope,
        errors: list[str],
        tables_used: list[str],
        seen_tables: set[str],
        columns_used: list[str],
        seen_columns: set[str],
    ) -> None:
        select_aliases = self._collect_select_aliases(select)

        # SELECT list expressions (do not allow SELECT-list aliases to self-reference here)
        for proj in select.expressions:
            self._validate_scalar_subtree(
                node=proj,
                scope=scope,
                select_aliases=frozenset(),
                errors=errors,
                tables_used=tables_used,
                seen_tables=seen_tables,
                columns_used=columns_used,
                seen_columns=seen_columns,
            )

        # JOIN ON / USING clauses
        for join in select.args.get("joins") or []:
            if isinstance(join, exp.Join):
                on_clause = join.args.get("on")
                if on_clause is not None:
                    self._validate_scalar_subtree(
                        node=on_clause,
                        scope=scope,
                        select_aliases=frozenset(),
                        errors=errors,
                        tables_used=tables_used,
                        seen_tables=seen_tables,
                        columns_used=columns_used,
                        seen_columns=seen_columns,
                    )
                for using_col in join.args.get("using") or []:
                    self._validate_scalar_subtree(
                        node=using_col,
                        scope=scope,
                        select_aliases=frozenset(),
                        errors=errors,
                        tables_used=tables_used,
                        seen_tables=seen_tables,
                        columns_used=columns_used,
                        seen_columns=seen_columns,
                    )

        # WHERE clause
        where_clause = select.args.get("where")
        if where_clause is not None:
            self._validate_scalar_subtree(
                node=where_clause,
                scope=scope,
                select_aliases=frozenset(),
                errors=errors,
                tables_used=tables_used,
                seen_tables=seen_tables,
                columns_used=columns_used,
                seen_columns=seen_columns,
            )

        # GROUP BY, HAVING, ORDER BY (PostgreSQL allows SELECT aliases here)
        for clause_key in ("group", "having", "order", "qualify"):
            clause = select.args.get(clause_key)
            if clause is not None:
                self._validate_scalar_subtree(
                    node=clause,
                    scope=scope,
                    select_aliases=select_aliases,
                    errors=errors,
                    tables_used=tables_used,
                    seen_tables=seen_tables,
                    columns_used=columns_used,
                    seen_columns=seen_columns,
                )

    def _validate_scalar_subtree(
        self,
        node: exp.Expression,
        scope: _QueryScope,
        select_aliases: frozenset[str],
        errors: list[str],
        tables_used: list[str],
        seen_tables: set[str],
        columns_used: list[str],
        seen_columns: set[str],
    ) -> None:
        """Walk scalar expressions, validating columns and recursing into nested subqueries."""
        if isinstance(node, exp.Subquery):
            self._validate_query_expr(
                expr=node.this,
                scope=scope,
                errors=errors,
                tables_used=tables_used,
                seen_tables=seen_tables,
                columns_used=columns_used,
                seen_columns=seen_columns,
            )
            return

        if isinstance(node, _ALLOWED_QUERY_TYPES):
            self._validate_query_expr(
                expr=node,
                scope=scope,
                errors=errors,
                tables_used=tables_used,
                seen_tables=seen_tables,
                columns_used=columns_used,
                seen_columns=seen_columns,
            )
            return

        if isinstance(node, exp.Column):
            self._validate_column_ref(
                col=node,
                scope=scope,
                select_aliases=select_aliases,
                errors=errors,
                columns_used=columns_used,
                seen_columns=seen_columns,
            )
            return

        for child in node.iter_expressions():
            self._validate_scalar_subtree(
                node=child,
                scope=scope,
                select_aliases=select_aliases,
                errors=errors,
                tables_used=tables_used,
                seen_tables=seen_tables,
                columns_used=columns_used,
                seen_columns=seen_columns,
            )

    def _validate_column_ref(
        self,
        col: exp.Column,
        scope: _QueryScope,
        select_aliases: frozenset[str],
        errors: list[str],
        columns_used: list[str],
        seen_columns: set[str],
    ) -> None:
        # Handle table.* (e.g., m.*)
        if isinstance(col.this, exp.Star):
            if col.table:
                alias_key = col.table.lower()
                source = scope.lookup_source(alias_key)
                if source is None:
                    errors.append(f"Wildcard '{col.table}.*' references unknown table or alias '{col.table}'.")
            return

        col_name = col.name
        if not col_name:
            return
        col_lower = col_name.lower()

        if col.db and is_forbidden_schema(col.db):
            errors.append(f"Column reference '{col.sql(dialect='postgres')}' targets restricted schema '{col.db}'.")
            return

        # Qualified column reference (e.g. t.col or schema.table.col)
        if col.table:
            table_key = col.table.lower()
            source = scope.lookup_source(table_key)
            if source is None:
                errors.append(
                    f"Column '{col.table}.{col_name}' references unknown or unauthorized table/alias '{col.table}'."
                )
                return

            if col.db and source.schema_name and col.db.lower() != source.schema_name:
                errors.append(
                    f"Column '{col.db}.{col.table}.{col_name}' schema does not match '{source.schema_name}'."
                )
                return

            if source.known_columns is not None and col_lower not in source.known_columns:
                target_label = source.table_name or col.table
                errors.append(
                    f"Column '{col_name}' does not exist or is not allowed on '{target_label}'."
                )
                return

            if source.kind == "table" and source.schema_name and source.table_name:
                canonical_tbl = self._allowlist.canonical_table_name(source.schema_name, source.table_name)
                canonical_col = self._allowlist.canonical_column_name(
                    source.schema_name, source.table_name, col_lower
                )
                ref = f"{canonical_tbl}.{canonical_col}"
                if ref not in seen_columns:
                    seen_columns.add(ref)
                    columns_used.append(ref)
            return

        # Unqualified column reference: allow SELECT-list aliases in GROUP BY / HAVING / ORDER BY.
        if col_lower in select_aliases:
            return

        visible_sources = scope.all_visible_sources()
        if not visible_sources:
            errors.append(f"Column '{col_name}' referenced without a valid table in FROM.")
            return

        matched_sources: list[_SourceColumns] = []
        has_dynamic_source = False
        for src in visible_sources:
            if src.known_columns is None:
                has_dynamic_source = True
            elif col_lower in src.known_columns:
                matched_sources.append(src)

        if not matched_sources and not has_dynamic_source:
            errors.append(
                f"Column '{col_name}' does not exist or is not allowed in the referenced tables."
            )
            return

        for src in matched_sources:
            if src.kind == "table" and src.schema_name and src.table_name:
                canonical_tbl = self._allowlist.canonical_table_name(src.schema_name, src.table_name)
                canonical_col = self._allowlist.canonical_column_name(
                    src.schema_name, src.table_name, col_lower
                )
                ref = f"{canonical_tbl}.{canonical_col}"
                if ref not in seen_columns:
                    seen_columns.add(ref)
                    columns_used.append(ref)
                break

    def _infer_select_output_columns(
        self,
        select: exp.Select,
        scope: _QueryScope,
    ) -> tuple[str, ...] | None:
        cols: list[str] = []
        seen: set[str] = set()

        def _add(name: str) -> None:
            lowered = name.lower()
            if lowered not in seen:
                seen.add(lowered)
                cols.append(name)

        for proj in select.expressions:
            if isinstance(proj, exp.Star):
                for src in scope.all_local_sources():
                    if src.ordered_columns is None:
                        return None
                    for c in src.ordered_columns:
                        _add(c)
            elif isinstance(proj, exp.Column) and isinstance(proj.this, exp.Star):
                if proj.table:
                    src = scope.lookup_source(proj.table.lower())
                    if src is None or src.ordered_columns is None:
                        return None
                    for c in src.ordered_columns:
                        _add(c)
            elif isinstance(proj, exp.Alias) and proj.alias:
                _add(proj.alias)
            elif isinstance(proj, exp.Column) and proj.name:
                _add(proj.name)
        return tuple(cols)
