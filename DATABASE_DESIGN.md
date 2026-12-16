# Database Design — Clarivo AI (Olist Dataset)

**Engine:** PostgreSQL 16 (`clarivo`)  
**Schema File:** [database/schema.sql](database/schema.sql)  
**Roles File:** [database/init/02-roles.sql](database/init/02-roles.sql)  

---

## 1. Design Principles

- **1-to-1 CSV Fidelity:** Every one of the 9 Olist CSV files maps to its own PostgreSQL table, preserving all original columns and names (including `product_name_lenght` and `product_description_lenght`).
- **Zero Data Loss:**
  - `order_reviews` uses a surrogate identity primary key (`review_row_id`) because 814 `review_id` values appear across multiple orders.
  - `geolocation` uses a surrogate identity primary key (`geolocation_id`) to preserve all 1,000,163 coordinate rows, including 261,831 exact duplicates.
  - `products.product_category_name` intentionally omits a strict FK to `categories` because 610 products have `NULL` categories and 13 products use 2 category names (`pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos`) absent from `product_category_name_translation.csv`.
- **Precision & Types:** Monetary columns use `NUMERIC(12,2)`; timestamps use `TIMESTAMP`; zip code prefixes use `VARCHAR(5)` to preserve leading zeros; state codes use `VARCHAR(2)`.

---

## 2. Tables & Keys

| Table | Source CSV | Primary Key | Foreign Keys |
|---|---|---|---|
| `customers` | `olist_customers_dataset.csv` | `customer_id` | — |
| `sellers` | `olist_sellers_dataset.csv` | `seller_id` | — |
| `categories` | `product_category_name_translation.csv` | `product_category_name` | — |
| `products` | `olist_products_dataset.csv` | `product_id` | — *(logical join to `categories`)* |
| `orders` | `olist_orders_dataset.csv` | `order_id` | `customer_id` → `customers(customer_id)` |
| `order_items` | `olist_order_items_dataset.csv` | `(order_id, order_item_id)` | `order_id` → `orders`, `product_id` → `products`, `seller_id` → `sellers` |
| `order_payments` | `olist_order_payments_dataset.csv` | `(order_id, payment_sequential)` | `order_id` → `orders(order_id)` |
| `order_reviews` | `olist_order_reviews_dataset.csv` | `review_row_id` (IDENTITY) | `order_id` → `orders(order_id)` |
| `geolocation` | `olist_geolocation_dataset.csv` | `geolocation_id` (IDENTITY) | — *(logical join via `zip_code_prefix`)* |

---

## 3. Entity Relationships

```
customers (1) ────── (1) orders
                           │
        ┌──────────────────┼──────────────────┐
        ▼                  ▼                  ▼
  order_items (N)    order_payments (N)  order_reviews (N)
   │        │
   ▼        ▼
products   sellers
   │
   └─(LEFT JOIN via product_category_name)─► categories

customers / sellers ──(zip_code_prefix)──► geolocation
```

---

## 4. Indexes

In addition to primary key indexes, 9 secondary indexes are defined on frequently joined and filtered columns:
- `idx_orders_customer` on `orders(customer_id)`
- `idx_order_items_product` on `order_items(product_id)`
- `idx_order_items_seller` on `order_items(seller_id)`
- `idx_order_payments_order` on `order_payments(order_id)`
- `idx_order_reviews_order` on `order_reviews(order_id)`
- `idx_products_category` on `products(product_category_name)`
- `idx_customers_zip` on `customers(customer_zip_code_prefix)`
- `idx_sellers_zip` on `sellers(seller_zip_code_prefix)`
- `idx_geolocation_zip` on `geolocation(geolocation_zip_code_prefix)`

---

## 5. Database Roles & Least-Privilege Access

- **`app_user`**: Non-superuser application role with `SELECT`, `INSERT`, `UPDATE`, and `DELETE` privileges on all tables in `public` (and sequence usage).
- **`app_readonly`**: Non-superuser, non-owner role for the future AI Text-to-SQL engine. Granted `SELECT` only; `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `CREATE`, `ALTER`, and `DROP` are revoked/denied.
