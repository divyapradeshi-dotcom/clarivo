from __future__ import annotations

import re
from dataclasses import dataclass

from app.clarification.semantic_layer import SchemaInventory, SemanticLayer
from app.schemas.schema_models import DatabaseSchema, RelationshipInfo, TableInfo


@dataclass(frozen=True)
class FewShotExample:
    """A schema-grounded question-to-PostgreSQL-SQL example."""

    category: str
    keywords: tuple[str, ...]
    question: str
    sql: str
    parameters: dict[str, object]


def _pick_display_columns(table: TableInfo, limit: int = 3) -> list[str]:
    cols = [c.name for c in table.columns[:limit]]
    return cols or ["*"]


def _find_col_for_table(fq_cols: list[str], table_name: str) -> str | None:
    prefix = f"{table_name}."
    for fq in fq_cols:
        if fq.startswith(prefix):
            return fq.split(".", 1)[1]
    return None


def _pick_primary_table(inventory: SchemaInventory) -> TableInfo | None:
    if not inventory.schema.tables:
        return None
    # Prefer a table that has both a numeric/date column and other columns
    for table in inventory.schema.tables:
        t = table.table_name
        if (
            _find_col_for_table(inventory.numeric_columns, t)
            and _find_col_for_table(inventory.categorical_columns, t)
        ):
            return table
    return inventory.schema.tables[0]


def _build_schema_grounded_examples(schema: DatabaseSchema) -> list[FewShotExample]:
    """Construct few-shot examples strictly from actual tables, columns, and FKs in `schema`."""
    if not schema.tables:
        return []

    inventory = SemanticLayer().build_inventory(schema)
    primary = _pick_primary_table(inventory)
    if primary is None or not primary.columns:
        return []

    t_name = primary.table_name
    display_cols = _pick_display_columns(primary, limit=3)
    cols_csv = ", ".join(display_cols)

    num_col = _find_col_for_table(inventory.numeric_columns, t_name)
    cat_col = _find_col_for_table(inventory.categorical_columns, t_name)
    date_col = _find_col_for_table(inventory.date_columns, t_name)
    pk_col = primary.primary_key[0] if primary.primary_key else primary.columns[0].name

    # Fallbacks across any table in the schema if primary lacks a type
    any_num_fq = inventory.numeric_columns[0] if inventory.numeric_columns else None
    any_cat_fq = inventory.categorical_columns[0] if inventory.categorical_columns else None
    any_date_fq = inventory.date_columns[0] if inventory.date_columns else None

    examples: list[FewShotExample] = []

    # 1. Simple SELECT
    examples.append(
        FewShotExample(
            category="simple_select",
            keywords=("list", "show", "all", "records", "rows", "select"),
            question=f"Show {t_name} records.",
            sql=f"SELECT {cols_csv} FROM {t_name} LIMIT 50;",
            parameters={},
        )
    )

    # 2. WHERE filter
    if cat_col:
        examples.append(
            FewShotExample(
                category="where_filter",
                keywords=("where", "filter", "only", "specific", "equal", "status", "category"),
                question=f"Show {t_name} where {cat_col} matches a specific value.",
                sql=f"SELECT {cols_csv} FROM {t_name} WHERE {cat_col} = :filter_value;",
                parameters={"filter_value": "<value>"},
            )
        )

    # 3. ORDER BY + LIMIT
    order_col = num_col or pk_col
    examples.append(
        FewShotExample(
            category="order_limit",
            keywords=("top", "highest", "largest", "most", "order", "sort", "limit", "best", "lowest"),
            question=f"Show the top 5 {t_name} ordered by {order_col} descending.",
            sql=f"SELECT {cols_csv} FROM {t_name} ORDER BY {order_col} DESC LIMIT :limit_val;",
            parameters={"limit_val": 5},
        )
    )

    # 4. COUNT and SUM
    if num_col:
        examples.append(
            FewShotExample(
                category="count_sum",
                keywords=("count", "total", "sum", "how many", "number of", "revenue", "sales"),
                question=f"What is the total count and sum of {num_col} in {t_name}?",
                sql=f"SELECT COUNT(*) AS total_count, COALESCE(SUM({num_col}), 0) AS total_{num_col} FROM {t_name};",
                parameters={},
            )
        )
    else:
        examples.append(
            FewShotExample(
                category="count",
                keywords=("count", "total", "how many", "number of"),
                question=f"How many records are in {t_name}?",
                sql=f"SELECT COUNT(*) AS total_count FROM {t_name};",
                parameters={},
            )
        )

    # 5. AVG and MIN/MAX
    if any_num_fq:
        nt, nc = any_num_fq.split(".", 1)
        examples.append(
            FewShotExample(
                category="avg_min_max",
                keywords=("average", "avg", "mean", "minimum", "min", "maximum", "max"),
                question=f"What are the average, minimum, and maximum {nc} values in {nt}?",
                sql=f"SELECT AVG({nc}) AS avg_{nc}, MIN({nc}) AS min_{nc}, MAX({nc}) AS max_{nc} FROM {nt};",
                parameters={},
            )
        )

    # 6. GROUP BY
    if cat_col and num_col:
        examples.append(
            FewShotExample(
                category="group_by",
                keywords=("group", "by", "per", "each", "breakdown", "wise"),
                question=f"Show total {num_col} grouped by {cat_col} in {t_name}.",
                sql=(
                    f"SELECT {cat_col}, COUNT(*) AS record_count, SUM({num_col}) AS total_{num_col} "
                    f"FROM {t_name} GROUP BY {cat_col} ORDER BY total_{num_col} DESC;"
                ),
                parameters={},
            )
        )
    elif any_cat_fq:
        ct, cc = any_cat_fq.split(".", 1)
        examples.append(
            FewShotExample(
                category="group_by",
                keywords=("group", "by", "per", "each", "breakdown", "wise"),
                question=f"Count {ct} grouped by {cc}.",
                sql=f"SELECT {cc}, COUNT(*) AS record_count FROM {ct} GROUP BY {cc} ORDER BY record_count DESC;",
                parameters={},
            )
        )

    # 7. JOIN operation using actual FK relationship
    if schema.relationships:
        rel: RelationshipInfo = schema.relationships[0]
        from_t = rel.from_table
        to_t = rel.to_table
        from_col = rel.from_columns[0]
        to_col = rel.to_columns[0]
        to_table_info = inventory.tables_by_name.get(to_t)
        to_display = (
            to_table_info.columns[1].name
            if to_table_info and len(to_table_info.columns) > 1
            else to_col
        )
        examples.append(
            FewShotExample(
                category="join",
                keywords=("join", "with", "across", "per", "related", "by"),
                question=f"Count {from_t} grouped by {to_t}.{to_display}.",
                sql=(
                    f"SELECT b.{to_display}, COUNT(*) AS record_count "
                    f"FROM {from_t} AS a "
                    f"JOIN {to_t} AS b ON a.{from_col} = b.{to_col} "
                    f"GROUP BY b.{to_display} ORDER BY record_count DESC;"
                ),
                parameters={},
            )
        )

    # 8. Date filtering with half-open interval
    if any_date_fq:
        dt, dc = any_date_fq.split(".", 1)
        examples.append(
            FewShotExample(
                category="date_filter",
                keywords=("today", "yesterday", "month", "year", "week", "quarter", "days", "date", "between", "since"),
                question=f"Count {dt} records within a resolved date range on {dc}.",
                sql=(
                    f"SELECT COUNT(*) AS record_count FROM {dt} "
                    f"WHERE {dc} >= :start_date AND {dc} < :end_date_exclusive;"
                ),
                parameters={"start_date": "2026-01-01", "end_date_exclusive": "2026-02-01"},
            )
        )

    # 9. Multiple conditions
    if cat_col and date_col:
        examples.append(
            FewShotExample(
                category="multiple_conditions",
                keywords=("and", "both", "multiple", "where", "filter"),
                question=f"Count {t_name} for a specific {cat_col} within a date range.",
                sql=(
                    f"SELECT COUNT(*) AS record_count FROM {t_name} "
                    f"WHERE {cat_col} = :filter_value "
                    f"AND {date_col} >= :start_date AND {date_col} < :end_date_exclusive;"
                ),
                parameters={
                    "filter_value": "<value>",
                    "start_date": "2026-01-01",
                    "end_date_exclusive": "2026-02-01",
                },
            )
        )

    # 10. Subquery
    if num_col:
        examples.append(
            FewShotExample(
                category="subquery",
                keywords=("above", "greater than average", "more than average", "below average", "subquery", "compare"),
                question=f"Show {t_name} where {num_col} is above the overall average.",
                sql=(
                    f"SELECT {cols_csv} FROM {t_name} "
                    f"WHERE {num_col} > (SELECT AVG({num_col}) FROM {t_name}) "
                    f"ORDER BY {num_col} DESC;"
                ),
                parameters={},
            )
        )

    return examples


def select_relevant_few_shot_examples(
    *,
    question: str,
    schema: DatabaseSchema,
    has_date_filter: bool = False,
    max_examples: int = 3,
) -> list[FewShotExample]:
    """Select up to `max_examples` schema-grounded few-shot examples relevant to `question`."""
    candidates = _build_schema_grounded_examples(schema)
    if not candidates or max_examples <= 0:
        return []

    q_lower = question.lower()
    q_tokens = set(re.findall(r"[a-z0-9_]+", q_lower))

    scored: list[tuple[int, int, FewShotExample]] = []
    for idx, ex in enumerate(candidates):
        score = 0
        for kw in ex.keywords:
            if " " in kw:
                if kw in q_lower:
                    score += 2
            elif kw in q_tokens:
                score += 2
        if has_date_filter and ex.category in ("date_filter", "multiple_conditions"):
            score += 3
        scored.append((score, -idx, ex))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in scored[:max_examples]]
