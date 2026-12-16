# Dataset Profile — Olist Brazilian E-Commerce Public Dataset

**Dataset Location:** `dataset/`  
**Total CSV Files:** 9  
**Total Records Across All Files:** 1,550,922  

---

## 1. File-by-File Summary

| CSV Filename | Rows | Columns | Exact Duplicate Rows | Primary Key Candidate |
|---|---:|---:|---:|---|
| `olist_customers_dataset.csv` | 99,441 | 5 | 0 | `customer_id` |
| `olist_sellers_dataset.csv` | 3,095 | 4 | 0 | `seller_id` |
| `product_category_name_translation.csv` | 71 | 2 | 0 | `product_category_name` |
| `olist_products_dataset.csv` | 32,951 | 9 | 0 | `product_id` |
| `olist_orders_dataset.csv` | 99,441 | 8 | 0 | `order_id` |
| `olist_order_items_dataset.csv` | 112,650 | 7 | 0 | `(order_id, order_item_id)` |
| `olist_order_payments_dataset.csv` | 103,886 | 5 | 0 | `(order_id, payment_sequential)` |
| `olist_order_reviews_dataset.csv` | 99,224 | 7 | 0 | `(review_id, order_id)` or surrogate key (`review_row_id`) |
| `olist_geolocation_dataset.csv` | 1,000,163 | 5 | 261,831 | Surrogate key (`geolocation_id`) |

---

## 2. Detailed Column & Data Quality Breakdown

### 2.1 `olist_customers_dataset.csv` (99,441 rows, 5 columns, 0 exact duplicates)
| Column | Detected Type | Missing Values | Unique Values | Max String Length | Notes |
|---|---|---:|---:|---:|---|
| `customer_id` | `str` | 0 | 99,441 | 32 | Primary key (order-level customer ID) |
| `customer_unique_id` | `str` | 0 | 96,096 | 32 | Actual unique customer identifier |
| `customer_zip_code_prefix` | `int64` | 0 | 14,994 | 5 | Read as string to preserve leading zeros |
| `customer_city` | `str` | 0 | 4,119 | 32 | |
| `customer_state` | `str` | 0 | 27 | 2 | Brazilian state UF code |

### 2.2 `olist_sellers_dataset.csv` (3,095 rows, 4 columns, 0 exact duplicates)
| Column | Detected Type | Missing Values | Unique Values | Max String Length | Notes |
|---|---|---:|---:|---:|---|
| `seller_id` | `str` | 0 | 3,095 | 32 | Primary key |
| `seller_zip_code_prefix` | `int64` | 0 | 2,246 | 5 | Read as string to preserve leading zeros |
| `seller_city` | `str` | 0 | 611 | 40 | |
| `seller_state` | `str` | 0 | 23 | 2 | Brazilian state UF code |

### 2.3 `product_category_name_translation.csv` (71 rows, 2 columns, 0 exact duplicates)
| Column | Detected Type | Missing Values | Unique Values | Max String Length | Notes |
|---|---|---:|---:|---:|---|
| `product_category_name` | `str` | 0 | 71 | 46 | Primary key (Portuguese category name) |
| `product_category_name_english` | `str` | 0 | 71 | 39 | English translation |

### 2.4 `olist_products_dataset.csv` (32,951 rows, 9 columns, 0 exact duplicates)
| Column | Detected Type | Missing Values | Unique Values | Max String Length | Notes |
|---|---|---:|---:|---:|---|
| `product_id` | `str` | 0 | 32,951 | 32 | Primary key |
| `product_category_name` | `str` | 610 | 73 | 46 | Note: 2 categories (`pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos`, 13 rows total) are not in `product_category_name_translation.csv` |
| `product_name_lenght` | `float64` | 610 | 66 | 2 | Integer values stored as float due to nulls; original spelling `lenght` preserved |
| `product_description_lenght` | `float64` | 610 | 2,960 | 4 | Integer values stored as float due to nulls; original spelling `lenght` preserved |
| `product_photos_qty` | `float64` | 610 | 19 | 2 | Integer values stored as float due to nulls |
| `product_weight_g` | `float64` | 2 | 2,204 | 5 | Integer values stored as float due to nulls |
| `product_length_cm` | `float64` | 2 | 99 | 3 | Integer values stored as float due to nulls |
| `product_height_cm` | `float64` | 2 | 102 | 3 | Integer values stored as float due to nulls |
| `product_width_cm` | `float64` | 2 | 95 | 3 | Integer values stored as float due to nulls |

### 2.5 `olist_orders_dataset.csv` (99,441 rows, 8 columns, 0 exact duplicates)
| Column | Detected Type | Missing Values | Unique Values | Max String Length | Notes |
|---|---|---:|---:|---:|---|
| `order_id` | `str` | 0 | 99,441 | 32 | Primary key |
| `customer_id` | `str` | 0 | 99,441 | 32 | Foreign key → `customers.customer_id` |
| `order_status` | `str` | 0 | 8 | 11 | e.g., `delivered`, `shipped`, `canceled` |
| `order_purchase_timestamp` | `str` (timestamp) | 0 | 98,875 | 19 | |
| `order_approved_at` | `str` (timestamp) | 160 | 90,733 | 19 | Nullable |
| `order_delivered_carrier_date` | `str` (timestamp) | 1,783 | 81,018 | 19 | Nullable |
| `order_delivered_customer_date` | `str` (timestamp) | 2,965 | 95,664 | 19 | Nullable |
| `order_estimated_delivery_date` | `str` (timestamp) | 0 | 459 | 19 | |

### 2.6 `olist_order_items_dataset.csv` (112,650 rows, 7 columns, 0 exact duplicates)
| Column | Detected Type | Missing Values | Unique Values | Max String Length | Notes |
|---|---|---:|---:|---:|---|
| `order_id` | `str` | 0 | 98,666 | 32 | Composite PK + FK → `orders.order_id` |
| `order_item_id` | `int64` | 0 | 21 | 2 | Composite PK (item sequence within order) |
| `product_id` | `str` | 0 | 32,951 | 32 | Foreign key → `products.product_id` |
| `seller_id` | `str` | 0 | 3,095 | 32 | Foreign key → `sellers.seller_id` |
| `shipping_limit_date` | `str` (timestamp) | 0 | 93,318 | 19 | |
| `price` | `float64` | 0 | 5,968 | 7 | Monetary value (`NUMERIC(12,2)`) |
| `freight_value` | `float64` | 0 | 6,999 | 6 | Monetary value (`NUMERIC(12,2)`) |

### 2.7 `olist_order_payments_dataset.csv` (103,886 rows, 5 columns, 0 exact duplicates)
| Column | Detected Type | Missing Values | Unique Values | Max String Length | Notes |
|---|---|---:|---:|---:|---|
| `order_id` | `str` | 0 | 99,440 | 32 | Composite PK + FK → `orders.order_id` |
| `payment_sequential` | `int64` | 0 | 29 | 2 | Composite PK |
| `payment_type` | `str` | 0 | 5 | 11 | e.g., `credit_card`, `boleto`, `voucher` |
| `payment_installments` | `int64` | 0 | 24 | 2 | |
| `payment_value` | `float64` | 0 | 29,077 | 8 | Monetary value (`NUMERIC(12,2)`) |

### 2.8 `olist_order_reviews_dataset.csv` (99,224 rows, 7 columns, 0 exact duplicates)
| Column | Detected Type | Missing Values | Unique Values | Max String Length | Notes |
|---|---|---:|---:|---:|---|
| `review_id` | `str` | 0 | 98,410 | 32 | 814 duplicate `review_id`s across different `order_id`s; `(review_id, order_id)` is unique |
| `order_id` | `str` | 0 | 98,673 | 32 | Foreign key → `orders.order_id` |
| `review_score` | `int64` | 0 | 5 | 1 | Values 1–5 |
| `review_comment_title` | `str` | 87,656 | 4,527 | 26 | Nullable |
| `review_comment_message` | `str` | 58,247 | 36,159 | 208 | Nullable |
| `review_creation_date` | `str` (timestamp) | 0 | 636 | 19 | |
| `review_answer_timestamp` | `str` (timestamp) | 0 | 98,248 | 19 | |

### 2.9 `olist_geolocation_dataset.csv` (1,000,163 rows, 5 columns, 261,831 exact duplicates)
| Column | Detected Type | Missing Values | Unique Values | Max String Length | Notes |
|---|---|---:|---:|---:|---|
| `geolocation_zip_code_prefix` | `int64` | 0 | 19,015 | 5 | Multiple lat/lng coordinates per zip prefix |
| `geolocation_lat` | `float64` | 0 | 717,372 | 23 | Latitude |
| `geolocation_lng` | `float64` | 0 | 717,615 | 19 | Longitude |
| `geolocation_city` | `str` | 0 | 8,011 | 38 | |
| `geolocation_state` | `str` | 0 | 27 | 2 | Brazilian state UF code |

---

## 3. Foreign Key & Referential Integrity Checks

All core foreign key relationships in the raw CSVs were verified with **0 orphan records**:
- `orders.customer_id` → `customers.customer_id`: **0 missing**
- `order_items.order_id` → `orders.order_id`: **0 missing**
- `order_items.product_id` → `products.product_id`: **0 missing**
- `order_items.seller_id` → `sellers.seller_id`: **0 missing**
- `order_payments.order_id` → `orders.order_id`: **0 missing**
- `order_reviews.order_id` → `orders.order_id`: **0 missing**

**Special Case (`products.product_category_name` → `categories.product_category_name`):**
- 610 products have `NULL` for `product_category_name`.
- 13 products have category names (`pc_gamer` and `portateis_cozinha_e_preparadores_de_alimentos`) that do **not** exist in `product_category_name_translation.csv`.
- **Safe Solution:** Do not enforce a strict foreign key constraint from `products.product_category_name` to `categories.product_category_name` (use a LEFT JOIN when translating category names, preserving all 32,951 product rows).

---

## 4. Table Relationships

- `customers (1) ──── (1) orders` via `customer_id`
- `orders (1) ──── (N) order_items` via `order_id`
- `products (1) ──── (N) order_items` via `product_id`
- `sellers (1) ──── (N) order_items` via `seller_id`
- `orders (1) ──── (N) order_payments` via `order_id`
- `orders (1) ──── (N) order_reviews` via `order_id`
- `categories (1) ──── (N) products` (logical relationship via `product_category_name`, left-joined due to 2 untranslated categories and 610 nulls)
- `geolocation` relates logically to `customers` and `sellers` via `zip_code_prefix` (many-to-many coordinate samples per zip prefix)
