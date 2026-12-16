from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from app.schemas.clarification_models import (
    AmbiguityCategory,
    BusinessDefinition,
    BusinessDefinitionsConfig,
    SemanticContext,
    SemanticMapping,
)
from app.schemas.schema_models import ColumnInfo, DatabaseSchema, TableInfo
from app.services.schema_cache import schema_cache

_NUMERIC_TYPE_KEYWORDS = (
    "numeric",
    "decimal",
    "money",
    "int",
    "bigint",
    "smallint",
    "real",
    "double",
    "float",
)
_DATE_TYPE_KEYWORDS = ("timestamp", "date", "time")
_MONETARY_HINTS = ("price", "amount", "total", "payment", "value", "revenue", "cost", "freight")
_QUANTITY_HINTS = ("qty", "quantity", "count", "units", "item_id", "items")


def _default_database_schema_provider(schema_name: str) -> DatabaseSchema:
    return schema_cache.get_schema(schema_name=schema_name)


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


@dataclass(frozen=True)
class SchemaInventory:
    """Indexed lookup of actual tables, columns, and types from DatabaseSchema."""

    schema: DatabaseSchema
    tables_by_name: dict[str, TableInfo]
    columns_by_table: dict[str, dict[str, ColumnInfo]]
    numeric_columns: list[str]
    monetary_columns: list[str]
    quantity_columns: list[str]
    date_columns: list[str]
    categorical_columns: list[str]
    relationships: list[str]


class SemanticLayer:
    """Builds and validates schema-grounded semantic context without inventing tables or columns."""

    def __init__(
        self,
        schema_provider: Callable[[str], DatabaseSchema] | None = None,
        business_definitions: BusinessDefinitionsConfig | dict[str, BusinessDefinition] | None = None,
    ) -> None:
        self._schema_provider = (
            schema_provider if schema_provider is not None else _default_database_schema_provider
        )
        if isinstance(business_definitions, BusinessDefinitionsConfig):
            self._business_config = business_definitions
        elif isinstance(business_definitions, dict):
            self._business_config = BusinessDefinitionsConfig(definitions=business_definitions)
        else:
            self._business_config = BusinessDefinitionsConfig()

    @property
    def business_config(self) -> BusinessDefinitionsConfig:
        """Return the configured optional business definitions."""
        return self._business_config

    def get_schema(self, schema_name: str = "public") -> DatabaseSchema:
        """Retrieve the current DatabaseSchema from the configured schema provider."""
        return self._schema_provider(schema_name)

    def build_inventory(self, schema: DatabaseSchema) -> SchemaInventory:
        """Index actual tables, columns, data types, and relationships from DatabaseSchema."""
        tables_by_name: dict[str, TableInfo] = {}
        columns_by_table: dict[str, dict[str, ColumnInfo]] = {}
        numeric_columns: list[str] = []
        monetary_columns: list[str] = []
        quantity_columns: list[str] = []
        date_columns: list[str] = []
        categorical_columns: list[str] = []

        for table in schema.tables:
            tname = table.table_name
            tables_by_name[tname] = table
            col_map: dict[str, ColumnInfo] = {}
            for col in table.columns:
                col_map[col.name] = col
                fq_col = f"{tname}.{col.name}"
                dtype = col.data_type.lower()
                cname = col.name.lower()

                if any(k in dtype for k in _DATE_TYPE_KEYWORDS):
                    date_columns.append(fq_col)
                elif any(k in dtype for k in _NUMERIC_TYPE_KEYWORDS):
                    numeric_columns.append(fq_col)
                    if any(h in cname for h in _MONETARY_HINTS):
                        monetary_columns.append(fq_col)
                    if any(h in cname for h in _QUANTITY_HINTS):
                        quantity_columns.append(fq_col)
                elif not col.is_primary_key and not col.is_foreign_key:
                    if any(k in dtype for k in ("char", "text", "varchar", "bool")):
                        categorical_columns.append(fq_col)

            columns_by_table[tname] = col_map

        relationships = [
            f"{rel.from_table}({', '.join(rel.from_columns)}) -> "
            f"{rel.to_table}({', '.join(rel.to_columns)})"
            for rel in schema.relationships
        ]

        return SchemaInventory(
            schema=schema,
            tables_by_name=tables_by_name,
            columns_by_table=columns_by_table,
            numeric_columns=numeric_columns,
            monetary_columns=monetary_columns,
            quantity_columns=quantity_columns,
            date_columns=date_columns,
            categorical_columns=categorical_columns,
            relationships=relationships,
        )

    def validate_mappings(
        self,
        mappings: list[SemanticMapping],
        inventory: SchemaInventory,
    ) -> list[SemanticMapping]:
        """Filter mappings so only actual tables and columns from the schema remain."""
        validated: list[SemanticMapping] = []
        for mapping in mappings:
            valid_tables = [t for t in mapping.mapped_tables if t in inventory.tables_by_name]
            valid_columns: list[str] = []
            for col_ref in mapping.mapped_columns:
                if "." in col_ref:
                    tname, cname = col_ref.split(".", 1)
                    if tname in inventory.columns_by_table and cname in inventory.columns_by_table[tname]:
                        valid_columns.append(col_ref)
                        if tname not in valid_tables:
                            valid_tables.append(tname)
            if valid_tables or valid_columns:
                validated.append(
                    SemanticMapping(
                        term=mapping.term,
                        mapped_tables=valid_tables,
                        mapped_columns=valid_columns,
                        confidence=mapping.confidence,
                        description=mapping.description,
                    )
                )
        return validated

    def analyze_question(
        self,
        question: str,
        *,
        schema_name: str = "public",
        extra_definitions: dict[str, BusinessDefinition] | None = None,
    ) -> tuple[SemanticContext, SchemaInventory]:
        """Analyze a question deterministically against the actual PostgreSQL schema."""
        schema = self.get_schema(schema_name)
        inventory = self.build_inventory(schema)
        q_lower = question.lower()
        tokens = set(_tokenize(question))

        known_mappings: list[SemanticMapping] = []
        assumptions: list[str] = []
        ambiguous_terms: list[str] = []
        missing_elements: list[AmbiguityCategory] = []

        # 1. Apply explicit business definitions (only if target exists in actual schema)
        merged_defs: dict[str, BusinessDefinition] = dict(self._business_config.definitions)
        if extra_definitions:
            merged_defs.update(extra_definitions)

        for key, bdef in merged_defs.items():
            term_lower = bdef.term.lower()
            if term_lower in q_lower or key.lower() in q_lower:
                mapped_tables: list[str] = []
                mapped_columns: list[str] = []
                if bdef.target_table and bdef.target_table in inventory.tables_by_name:
                    mapped_tables.append(bdef.target_table)
                    if (
                        bdef.target_column
                        and bdef.target_column in inventory.columns_by_table[bdef.target_table]
                    ):
                        mapped_columns.append(f"{bdef.target_table}.{bdef.target_column}")
                if mapped_tables or mapped_columns:
                    known_mappings.append(
                        SemanticMapping(
                            term=bdef.term,
                            mapped_tables=mapped_tables,
                            mapped_columns=mapped_columns,
                            confidence="known",
                            description=bdef.description,
                        )
                    )

        # 2. Direct schema matches (tables & columns mentioned in question)
        already_mapped_terms = {m.term.lower() for m in known_mappings}
        for tname, table in inventory.tables_by_name.items():
            t_tokens = set(_tokenize(tname))
            singular = tname[:-1] if tname.endswith("s") and len(tname) > 2 else tname
            if tname.lower() in q_lower or singular.lower() in tokens or t_tokens.issubset(tokens):
                if tname.lower() not in already_mapped_terms:
                    known_mappings.append(
                        SemanticMapping(
                            term=tname,
                            mapped_tables=[tname],
                            mapped_columns=[],
                            confidence="known",
                            description=table.description,
                        )
                    )
                    already_mapped_terms.add(tname.lower())

            for cname, col in inventory.columns_by_table[tname].items():
                if cname.lower() in q_lower and cname.lower() not in already_mapped_terms:
                    known_mappings.append(
                        SemanticMapping(
                            term=cname,
                            mapped_tables=[tname],
                            mapped_columns=[f"{tname}.{cname}"],
                            confidence="known",
                            description=col.description,
                        )
                    )
                    already_mapped_terms.add(cname.lower())

        # 3. Detect ambiguous business terms grounded in actual schema
        # e.g., "sales" or "revenue" when multiple monetary columns exist and no explicit definition
        if any(w in tokens for w in ("sales", "revenue", "earnings", "income")):
            if not any(m.term.lower() in ("sales", "revenue") and m.confidence == "known" for m in known_mappings):
                if len(inventory.monetary_columns) > 1:
                    ambiguous_terms.append("sales/revenue")
                    missing_elements.append("multiple_columns")
                    assumptions.append(
                        f"Multiple monetary columns exist ({', '.join(inventory.monetary_columns[:4])}); "
                        "cannot assume which metric is intended without clarification."
                    )
                elif not inventory.monetary_columns and not inventory.numeric_columns:
                    ambiguous_terms.append("sales/revenue")
                else:
                    missing_elements.append("missing_metric")

        # Ranking without explicit criteria: "best", "top", "best-selling", "worst"
        if any(w in q_lower for w in ("best-selling", "best selling", "top ", "best ", "highest", "most popular")):
            has_explicit_metric = any(
                w in q_lower
                for w in ("by revenue", "by price", "by quantity", "by count", "by orders", "by units", "by score", "by rating")
            )
            if not has_explicit_metric:
                ambiguous_terms.append("ranking_criteria")
                missing_elements.append("unclear_ranking")

        # Time-dependent terms without explicit range: "recent", "lately", "monthly", "trend"
        if any(w in tokens for w in ("recent", "recently", "lately", "current")):
            if inventory.date_columns and not self._business_config.default_time_rule:
                ambiguous_terms.append("recent_time_period")
                missing_elements.append("missing_time_period")

        # Generic "show me <entity>" without grouping or metric when entity is transactional
        if re.search(r"\b(trend|breakdown|summary|performance|report)\b", q_lower):
            if "missing_grouping" not in missing_elements:
                missing_elements.append("missing_grouping")

        # Ambiguous pronoun references to prior questions
        if re.search(r"\b(those|them|that|same|previous)\b", q_lower):
            missing_elements.append("ambiguous_reference")

        table_summaries = {
            t.table_name: [f"{c.name} ({c.data_type})" for c in t.columns]
            for t in schema.tables
        }

        context = SemanticContext(
            schema_name=schema.schema_name,
            available_tables=list(inventory.tables_by_name.keys()),
            table_summaries=table_summaries,
            relationships=inventory.relationships,
            known_mappings=known_mappings,
            assumptions=assumptions,
            ambiguous_terms=ambiguous_terms,
            missing_elements=missing_elements,
            unsupported_reasons=[],
        )
        return context, inventory
