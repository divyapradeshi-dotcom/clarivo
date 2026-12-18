from __future__ import annotations

from collections.abc import Iterable

from app.schemas.schema_models import DatabaseSchema, TableInfo

TABLE_DESCRIPTIONS: dict[str, str] = {
    "customers": "Customer records and locations (one row per customer_id).",
    "sellers": "Marketplace sellers and their locations.",
    "categories": "Product category names in Portuguese and English.",
    "products": "Product catalog with category, dimensions, and weight.",
    "orders": "Orders with status and purchase, approval, and delivery timestamps.",
    "order_items": "Line items in each order with product, seller, price, and freight.",
    "order_payments": "Payment transactions for orders (method, installments, value).",
    "order_reviews": "Customer reviews and rating scores for orders.",
    "geolocation": "Brazilian zip code prefixes mapped to latitude/longitude.",
}

COLUMN_DESCRIPTIONS: dict[tuple[str, str], str] = {
    ("customers", "customer_id"): "Customer key used to join orders.customer_id.",
    ("customers", "customer_unique_id"): "Stable identifier of a real customer across orders; use for distinct customer counts.",
    ("customers", "customer_city"): "Customer city name.",
    ("customers", "customer_state"): "Two-letter Brazilian state code.",
    ("customers", "customer_zip_code_prefix"): "First digits of the customer's Brazilian zip code.",
    ("sellers", "seller_id"): "Seller key used to join order_items.seller_id.",
    ("sellers", "seller_city"): "Seller city name.",
    ("sellers", "seller_state"): "Two-letter Brazilian state code.",
    ("categories", "product_category_name"): "Category name in Portuguese.",
    ("categories", "product_category_name_english"): "Category name in English.",
    ("products", "product_id"): "Product key used to join order_items.product_id.",
    ("products", "product_category_name"): "Product category key joined to categories.product_category_name.",
    ("products", "product_weight_g"): "Product weight in grams.",
    ("orders", "order_id"): "Unique order identifier; joins order_items, order_payments, and order_reviews.",
    ("orders", "customer_id"): "Customer key for the order; joins customers.customer_id.",
    ("orders", "order_status"): "Order status such as delivered, shipped, canceled, or unavailable.",
    ("orders", "order_purchase_timestamp"): "Timestamp when the order was placed; primary date column for order and revenue trends.",
    ("orders", "order_approved_at"): "Timestamp when payment was approved.",
    ("orders", "order_delivered_customer_date"): "Timestamp when the order was delivered to the customer.",
    ("orders", "order_estimated_delivery_date"): "Estimated delivery date promised to the customer.",
    ("order_items", "order_id"): "Order identifier; joins orders.order_id.",
    ("order_items", "order_item_id"): "Sequential item number within the order.",
    ("order_items", "product_id"): "Product identifier; joins products.product_id.",
    ("order_items", "seller_id"): "Seller identifier; joins sellers.seller_id.",
    ("order_items", "price"): "Item sale price in BRL.",
    ("order_items", "freight_value"): "Shipping cost for the item in BRL.",
    ("order_items", "shipping_limit_date"): "Seller shipping deadline for the item.",
    ("order_payments", "order_id"): "Order identifier; joins orders.order_id.",
    ("order_payments", "payment_type"): "Payment method (credit_card, boleto, voucher, debit_card, etc.).",
    ("order_payments", "payment_installments"): "Number of installment payments.",
    ("order_payments", "payment_value"): "Payment amount in BRL; primary column for revenue.",
    ("order_reviews", "order_id"): "Order identifier; joins orders.order_id.",
    ("order_reviews", "review_score"): "Customer rating from 1 (worst) to 5 (best).",
    ("order_reviews", "review_comment_title"): "Optional review title.",
    ("order_reviews", "review_comment_message"): "Optional review comment text.",
    ("order_reviews", "review_creation_date"): "Date the review was created.",
    ("order_reviews", "review_answer_timestamp"): "Timestamp when the review was answered.",
    ("geolocation", "geolocation_zip_code_prefix"): "First digits of the Brazilian zip code.",
    ("geolocation", "geolocation_lat"): "Latitude for the zip code prefix.",
    ("geolocation", "geolocation_lng"): "Longitude for the zip code prefix.",
    ("geolocation", "geolocation_city"): "City name for the zip code prefix.",
    ("geolocation", "geolocation_state"): "Two-letter Brazilian state code.",
}


def build_ask_schema(
    schema: DatabaseSchema,
    *,
    allowed_tables: Iterable[str],
    hidden_columns: Iterable[str],
) -> DatabaseSchema:
    """Return a filtered copy of schema for the AI assistant with descriptions added."""
    allowed = {table.strip().lower() for table in allowed_tables if table and table.strip()}
    hidden = {column.strip().lower() for column in hidden_columns if column and column.strip()}

    filtered_tables: list[TableInfo] = []
    included_names: set[str] = set()

    for table in schema.tables:
        table_lower = table.table_name.strip().lower()
        if allowed and table_lower not in allowed:
            continue
        included_names.add(table_lower)
        columns = []
        for column in table.columns:
            if column.name.strip().lower() in hidden:
                continue
            description = column.description or COLUMN_DESCRIPTIONS.get(
                (table_lower, column.name.strip().lower())
            )
            columns.append(column.model_copy(update={"description": description}))
        description = table.description or TABLE_DESCRIPTIONS.get(table_lower)
        filtered_tables.append(
            table.model_copy(update={"description": description, "columns": columns})
        )

    filtered_relationships = [
        relationship
        for relationship in schema.relationships
        if relationship.from_table.strip().lower() in included_names
        and relationship.to_table.strip().lower() in included_names
    ]

    return schema.model_copy(
        update={
            "tables": filtered_tables,
            "relationships": filtered_relationships,
        }
    )
