# Database Verification Report — Clarivo AI

**PostgreSQL Version:** PostgreSQL 16.16 (Docker container `clarivo_postgres`)  
**Database:** `clarivo`  

---

## 1. Verification Checklist

| # | Check | Result | Details |
|---|---|---|---|
| 1 | PostgreSQL starts successfully | PASS | `clarivo_postgres` running and `healthy` on port `5432` |
| 2 | All expected tables exist | PASS | All 9 tables present in `public` schema |
| 3 | All CSV records imported | PASS | 1,550,922 total rows imported, 0 failed rows |
| 4 | DB row counts match CSV counts | PASS | Exact 1:1 match across all 9 tables |
| 5 | Primary keys are valid | PASS | All 9 primary keys active and verified |
| 6 | Foreign key relationships are valid | PASS | All 6 foreign key constraints active with 0 orphans |
| 7 | Indexes exist | PASS | All 9 PK indexes + 9 secondary indexes present |
| 8 | NULL values handled correctly | PASS | Stored as SQL `NULL` (e.g., 2,965 undelivered orders, 610 null product categories, 87,656 null review titles) |
| 9 | `app_readonly` can execute `SELECT` | PASS | Executed analytical queries successfully |
| 10 | `app_readonly` cannot mutate data/schema | PASS | `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, `CREATE` all blocked with `InsufficientPrivilege`; `rolsuper = False` |

---

## 2. Row Count Verification (DB vs. CSV)

| Table | CSV File | CSV Rows | PostgreSQL Rows | Status |
|---|---|---:|---:|---|
| `customers` | `olist_customers_dataset.csv` | 99,441 | 99,441 | MATCH |
| `sellers` | `olist_sellers_dataset.csv` | 3,095 | 3,095 | MATCH |
| `categories` | `product_category_name_translation.csv` | 71 | 71 | MATCH |
| `products` | `olist_products_dataset.csv` | 32,951 | 32,951 | MATCH |
| `orders` | `olist_orders_dataset.csv` | 99,441 | 99,441 | MATCH |
| `order_items` | `olist_order_items_dataset.csv` | 112,650 | 112,650 | MATCH |
| `order_payments` | `olist_order_payments_dataset.csv` | 103,886 | 103,886 | MATCH |
| `order_reviews` | `olist_order_reviews_dataset.csv` | 99,224 | 99,224 | MATCH |
| `geolocation` | `olist_geolocation_dataset.csv` | 1,000,163 | 1,000,163 | MATCH |
| **Total** | **9 files** | **1,550,922** | **1,550,922** | **MATCH** |

---

## 3. Sample Analytical SQL Queries (Executed as `app_readonly`)

### Query 1: `SELECT`, `WHERE`, `ORDER BY`, `LIMIT` — Top 5 delivered orders by payment value
```sql
SELECT o.order_id, o.order_status, p.payment_type, p.payment_value
FROM orders o
JOIN order_payments p ON o.order_id = p.order_id
WHERE o.order_status = 'delivered'
ORDER BY p.payment_value DESC
LIMIT 5;
```
| `order_id` | `order_status` | `payment_type` | `payment_value` |
|---|---|---|---:|
| `03caa2c082116e1d31e67e9ae3700499` | `delivered` | `credit_card` | 13664.08 |
| `736e1922ae60d0d6a89247b851902527` | `delivered` | `boleto` | 7274.88 |
| `0812eb902a67711a1cb742b3cdaa65ae` | `delivered` | `credit_card` | 6929.31 |
| `fefacc66af859508bf1a7934eab1e97f` | `delivered` | `boleto` | 6922.21 |
| `f5136e38d1a14a4dbd87dff67da82701` | `delivered` | `boleto` | 6726.66 |

### Query 2: `GROUP BY`, `COUNT`, `SUM`, `AVG` — Payments by payment type
```sql
SELECT payment_type,
       COUNT(*) AS payment_count,
       ROUND(SUM(payment_value), 2) AS total_revenue,
       ROUND(AVG(payment_value), 2) AS avg_payment
FROM order_payments
GROUP BY payment_type
ORDER BY total_revenue DESC;
```
| `payment_type` | `payment_count` | `total_revenue` | `avg_payment` |
|---|---:|---:|---:|
| `credit_card` | 76,795 | 12,542,084.19 | 163.32 |
| `boleto` | 19,784 | 2,869,361.27 | 145.03 |
| `voucher` | 5,775 | 379,436.87 | 65.70 |
| `debit_card` | 1,529 | 217,989.79 | 142.57 |
| `not_defined` | 3 | 0.00 | 0.00 |

### Query 3: Multi-table `JOIN` — Top 5 English product categories by gross sales
```sql
SELECT COALESCE(c.product_category_name_english, p.product_category_name, 'uncategorized') AS category,
       COUNT(oi.order_item_id) AS items_sold,
       ROUND(SUM(oi.price), 2) AS gross_sales
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
LEFT JOIN categories c ON p.product_category_name = c.product_category_name
GROUP BY 1
ORDER BY gross_sales DESC
LIMIT 5;
```
| `category` | `items_sold` | `gross_sales` |
|---|---:|---:|
| `health_beauty` | 9,670 | 1,258,681.34 |
| `watches_gifts` | 5,991 | 1,205,005.68 |
| `bed_bath_table` | 11,115 | 1,036,988.68 |
| `sports_leisure` | 8,641 | 988,048.97 |
| `computers_accessories` | 7,827 | 911,954.32 |

### Query 4: Date-based analysis — Monthly delivered orders & GMV in 2018
```sql
SELECT DATE_TRUNC('month', o.order_purchase_timestamp)::DATE AS order_month,
       COUNT(DISTINCT o.order_id) AS total_orders,
       ROUND(SUM(oi.price + oi.freight_value), 2) AS total_gmv
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
WHERE o.order_purchase_timestamp >= '2018-01-01'
  AND o.order_purchase_timestamp < '2019-01-01'
  AND o.order_status = 'delivered'
GROUP BY 1
ORDER BY 1;
```
| `order_month` | `total_orders` | `total_gmv` |
|---|---:|---:|
| `2018-01-01` | 7,069 | 1,077,887.46 |
| `2018-02-01` | 6,555 | 966,168.41 |
| `2018-03-01` | 7,003 | 1,120,598.24 |
| `2018-04-01` | 6,798 | 1,132,878.93 |
| `2018-05-01` | 6,749 | 1,128,774.52 |
| `2018-06-01` | 6,099 | 1,011,978.29 |
| `2018-07-01` | 6,159 | 1,027,807.28 |
| `2018-08-01` | 6,351 | 985,491.64 |

### Query 5: Subquery — Top 5 sellers above average seller revenue
```sql
SELECT s.seller_id, s.seller_state, ROUND(SUM(oi.price), 2) AS seller_revenue
FROM sellers s
JOIN order_items oi ON s.seller_id = oi.seller_id
GROUP BY s.seller_id, s.seller_state
HAVING SUM(oi.price) > (
    SELECT AVG(rev)
    FROM (
        SELECT SUM(price) AS rev
        FROM order_items
        GROUP BY seller_id
    ) sub
)
ORDER BY seller_revenue DESC
LIMIT 5;
```
| `seller_id` | `seller_state` | `seller_revenue` |
|---|---|---:|
| `4869f7a5dfa277a7dca6462dcf3b52b2` | `SP` | 229,472.63 |
| `53243585a1d6dc2643021fd1853d8905` | `BA` | 222,776.05 |
| `4a3ca9315b744ce9f8e9374361493884` | `SP` | 200,472.92 |
| `fa1c13f2614d7b5c4749cbc52fecda94` | `SP` | 194,042.03 |
| `7c67e1448b00f6e969d365cea6b010ab` | `SP` | 187,923.89 |
