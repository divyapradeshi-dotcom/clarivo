"""Bulk import script for the Olist Brazilian E-Commerce dataset into PostgreSQL 16."""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from typing import Any

import pandas as pd
import psycopg
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATASET_DIR = BASE_DIR / "dataset"

# Ordered parent-before-child to satisfy foreign key constraints
TABLE_LOAD_ORDER: list[dict[str, Any]] = [
    {
        "table": "customers",
        "csv": "olist_customers_dataset.csv",
        "columns": [
            "customer_id",
            "customer_unique_id",
            "customer_zip_code_prefix",
            "customer_city",
            "customer_state",
        ],
        "int_cols": [],
        "float_cols": [],
        "ts_cols": [],
    },
    {
        "table": "sellers",
        "csv": "olist_sellers_dataset.csv",
        "columns": [
            "seller_id",
            "seller_zip_code_prefix",
            "seller_city",
            "seller_state",
        ],
        "int_cols": [],
        "float_cols": [],
        "ts_cols": [],
    },
    {
        "table": "categories",
        "csv": "product_category_name_translation.csv",
        "columns": [
            "product_category_name",
            "product_category_name_english",
        ],
        "int_cols": [],
        "float_cols": [],
        "ts_cols": [],
    },
    {
        "table": "products",
        "csv": "olist_products_dataset.csv",
        "columns": [
            "product_id",
            "product_category_name",
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ],
        "int_cols": [
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ],
        "float_cols": [],
        "ts_cols": [],
    },
    {
        "table": "orders",
        "csv": "olist_orders_dataset.csv",
        "columns": [
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
        "int_cols": [],
        "float_cols": [],
        "ts_cols": [
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
    },
    {
        "table": "order_items",
        "csv": "olist_order_items_dataset.csv",
        "columns": [
            "order_id",
            "order_item_id",
            "product_id",
            "seller_id",
            "shipping_limit_date",
            "price",
            "freight_value",
        ],
        "int_cols": ["order_item_id"],
        "float_cols": ["price", "freight_value"],
        "ts_cols": ["shipping_limit_date"],
    },
    {
        "table": "order_payments",
        "csv": "olist_order_payments_dataset.csv",
        "columns": [
            "order_id",
            "payment_sequential",
            "payment_type",
            "payment_installments",
            "payment_value",
        ],
        "int_cols": ["payment_sequential", "payment_installments"],
        "float_cols": ["payment_value"],
        "ts_cols": [],
    },
    {
        "table": "order_reviews",
        "csv": "olist_order_reviews_dataset.csv",
        "columns": [
            "review_id",
            "order_id",
            "review_score",
            "review_comment_title",
            "review_comment_message",
            "review_creation_date",
            "review_answer_timestamp",
        ],
        "int_cols": ["review_score"],
        "float_cols": [],
        "ts_cols": ["review_creation_date", "review_answer_timestamp"],
    },
    {
        "table": "geolocation",
        "csv": "olist_geolocation_dataset.csv",
        "columns": [
            "geolocation_zip_code_prefix",
            "geolocation_lat",
            "geolocation_lng",
            "geolocation_city",
            "geolocation_state",
        ],
        "int_cols": [],
        "float_cols": ["geolocation_lat", "geolocation_lng"],
        "ts_cols": [],
    },
]


def read_csv_safely(csv_path: Path) -> pd.DataFrame:
    """Read CSV preserving strings/leading zeros and handling encoding."""
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return pd.read_csv(
                csv_path,
                dtype=str,
                keep_default_na=True,
                na_values=["", "NA", "null", "NULL"],
                encoding=enc,
            )
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("utf-8", b"", 0, 1, f"Unable to decode {csv_path}")


def clean_dataframe(df: pd.DataFrame, spec: dict[str, Any]) -> pd.DataFrame:
    """Cast numeric and timestamp columns cleanly while preserving NULLs."""
    df = df[spec["columns"]].copy()

    for col in spec["int_cols"]:
        numeric = pd.to_numeric(df[col], errors="raise")
        df[col] = numeric.astype("Int64")

    for col in spec["float_cols"]:
        df[col] = pd.to_numeric(df[col], errors="raise")

    for col in spec["ts_cols"]:
        parsed = pd.to_datetime(df[col], errors="raise")
        df[col] = parsed.dt.strftime("%Y-%m-%d %H:%M:%S")
        df.loc[parsed.isna(), col] = None

    return df


def row_to_tuple(row: tuple[Any, ...]) -> tuple[Any, ...]:
    """Convert pandas NA/NaN values in a row tuple to Python None."""
    cleaned: list[Any] = []
    for val in row:
        if val is None or pd.isna(val):
            cleaned.append(None)
        elif hasattr(val, "item"):
            cleaned.append(val.item())
        else:
            cleaned.append(val)
    return tuple(cleaned)


def import_table(
    conn: psycopg.Connection,
    spec: dict[str, Any],
    chunk_size: int = 25_000,
) -> tuple[int, int]:
    """Import a single CSV into its target PostgreSQL table using COPY."""
    table = spec["table"]
    csv_path = DATASET_DIR / spec["csv"]
    columns = spec["columns"]

    if not csv_path.exists():
        raise FileNotFoundError(f"Missing CSV file: {csv_path}")

    t0 = time.perf_counter()
    raw_df = read_csv_safely(csv_path)
    total_csv_rows = len(raw_df)
    df = clean_dataframe(raw_df, spec)

    col_list = ", ".join(columns)
    copy_sql = f"COPY {table} ({col_list}) FROM STDIN"
    placeholders = ", ".join(["%s"] * len(columns))
    insert_sql = f"INSERT INTO {table} ({col_list}) VALUES ({placeholders})"

    inserted = 0
    failed = 0

    rows_iter = [row_to_tuple(r) for r in df.itertuples(index=False, name=None)]

    for start in range(0, total_csv_rows, chunk_size):
        chunk = rows_iter[start : start + chunk_size]
        try:
            with conn.transaction():
                with conn.cursor() as cur:
                    with cur.copy(copy_sql) as copy:
                        for r in chunk:
                            copy.write_row(r)
            inserted += len(chunk)
        except Exception as chunk_err:
            print(
                f"  [WARN] Chunk {start}-{start + len(chunk)} failed for {table}: {chunk_err}. "
                "Falling back to row-by-row diagnostics..."
            )
            for offset, r in enumerate(chunk):
                row_num = start + offset + 1
                try:
                    with conn.transaction():
                        with conn.cursor() as cur:
                            cur.execute(insert_sql, r)
                    inserted += 1
                except Exception as row_err:
                    failed += 1
                    print(f"  [ERROR] {table} CSV row {row_num} failed: {row_err} | data={r}")

        print(
            f"  {table}: processed {min(start + len(chunk), total_csv_rows):,}/{total_csv_rows:,} rows",
            flush=True,
        )

    elapsed = time.perf_counter() - t0
    print(
        f"[DONE] {table}: {inserted:,} inserted, {failed:,} failed "
        f"(CSV rows: {total_csv_rows:,}) in {elapsed:.2f}s\n"
    )
    return inserted, failed


def main() -> int:
    parser = argparse.ArgumentParser(description="Import Olist CSVs into PostgreSQL.")
    parser.add_argument(
        "--truncate",
        action="store_true",
        help="Truncate existing tables before importing.",
    )
    args = parser.parse_args()

    load_dotenv(BASE_DIR / ".env")
    host = os.getenv("POSTGRES_HOST", "localhost")
    port = os.getenv("POSTGRES_PORT", "5432")
    dbname = os.getenv("POSTGRES_DB", "clarivo")
    user = os.getenv("POSTGRES_USER", "clarivo_user")
    password = os.getenv("POSTGRES_PASSWORD")

    if not password:
        print("ERROR: POSTGRES_PASSWORD is not set in .env", file=sys.stderr)
        return 1

    dsn = f"host={host} port={port} dbname={dbname} user={user} password={password}"

    total_inserted = 0
    total_failed = 0

    with psycopg.connect(dsn) as conn:
        if args.truncate:
            tables_rev = ", ".join(s["table"] for s in reversed(TABLE_LOAD_ORDER))
            print(f"Truncating tables: {tables_rev}")
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute(f"TRUNCATE TABLE {tables_rev} RESTART IDENTITY CASCADE;")

        for spec in TABLE_LOAD_ORDER:
            ins, fail = import_table(conn, spec)
            total_inserted += ins
            total_failed += fail

    print("=" * 60)
    print(f"IMPORT SUMMARY: {total_inserted:,} rows inserted, {total_failed:,} rows failed.")
    return 1 if total_failed > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
