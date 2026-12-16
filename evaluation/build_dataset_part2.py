"""Follow-up and complex items for the Phase 13 evaluation dataset."""

from __future__ import annotations

from typing import Any, Callable

LAST30_START = "2018-09-17"
LAST30_END = "2018-10-18"
Y2017_START = "2017-01-01"
Y2017_END = "2018-01-01"
Y2018_START = "2018-01-01"
Y2018_MID = "2018-07-01"


def _follow_up_items(item: Callable[..., dict[str, Any]]) -> list[dict]:
    rows = [
        (
            ["Show total payment value by customer state.", "Only include customers in SP."],
            "SELECT c.customer_state, SUM(op.payment_value) AS total_payment_value FROM customers c JOIN orders o ON o.customer_id = c.customer_id JOIN order_payments op ON op.order_id = o.order_id WHERE c.customer_state = 'SP' GROUP BY c.customer_state",
            False, "Follow-up adds a filter from the previous turn.",
        ),
        (
            ["List the top 10 sellers by total item revenue.", "Only include sellers from SP."],
            "SELECT s.seller_id, SUM(oi.price) AS total_revenue FROM order_items oi JOIN sellers s ON s.seller_id = oi.seller_id WHERE s.seller_state = 'SP' GROUP BY s.seller_id ORDER BY total_revenue DESC, s.seller_id LIMIT 10",
            True, "Follow-up adds a seller-state filter to the ranking.",
        ),
        (
            ["Show order counts by status for 2017.", "Only show delivered orders."],
            f"SELECT order_status, COUNT(*) AS order_count FROM orders WHERE order_status = 'delivered' AND order_purchase_timestamp >= TIMESTAMP '{Y2017_START}' AND order_purchase_timestamp < TIMESTAMP '{Y2017_END}' GROUP BY order_status",
            False, "Follow-up narrows to delivered orders in 2017.",
        ),
        (
            ["Show monthly total payment value for 2017.", "Only include credit card payments."],
            f"SELECT DATE_TRUNC('month', o.order_purchase_timestamp) AS month, SUM(op.payment_value) AS total_payment_value FROM orders o JOIN order_payments op ON op.order_id = o.order_id WHERE o.order_purchase_timestamp >= TIMESTAMP '{Y2017_START}' AND o.order_purchase_timestamp < TIMESTAMP '{Y2017_END}' AND op.payment_type = 'credit_card' GROUP BY 1 ORDER BY 1",
            False, "Follow-up adds a payment-type filter.",
        ),
        (
            ["Show average review score by product category.", "Only include reviews with a score below 3."],
            "SELECT p.product_category_name, AVG(r.review_score) AS average_review_score FROM order_reviews r JOIN order_items oi ON oi.order_id = r.order_id JOIN products p ON p.product_id = oi.product_id WHERE r.review_score < 3 GROUP BY p.product_category_name ORDER BY p.product_category_name",
            False, "Follow-up adds a low-score review filter.",
        ),
        (
            ["Show total freight value by seller state.", "Sort by total freight descending."],
            "SELECT s.seller_state, SUM(oi.freight_value) AS total_freight FROM order_items oi JOIN sellers s ON s.seller_id = oi.seller_id GROUP BY s.seller_state ORDER BY total_freight DESC, s.seller_state",
            True, "Follow-up asks for descending ordering.",
        ),
        (
            ["Show order counts by customer state.", "Limit the result to the 5 states with the most orders."],
            "SELECT c.customer_state, COUNT(*) AS order_count FROM orders o JOIN customers c ON c.customer_id = o.customer_id GROUP BY c.customer_state ORDER BY order_count DESC, c.customer_state LIMIT 5",
            True, "Follow-up adds top-5 ordering and limit.",
        ),
        (
            ["Show total item revenue by product category.", "Only include categories with more than 100 items sold."],
            "SELECT p.product_category_name, SUM(oi.price) AS total_revenue FROM order_items oi JOIN products p ON p.product_id = oi.product_id GROUP BY p.product_category_name HAVING COUNT(*) > 100 ORDER BY p.product_category_name",
            False, "Follow-up adds a HAVING condition on units sold.",
        ),
        (
            ["Show total payment value by payment type.", "Exclude voucher payments."],
            "SELECT payment_type, SUM(payment_value) AS total_payment_value FROM order_payments WHERE payment_type <> 'voucher' GROUP BY payment_type ORDER BY payment_type",
            False, "Follow-up adds a payment-type exclusion.",
        ),
        (
            ["Show monthly order counts for 2018.", "Only include orders placed before July 2018."],
            f"SELECT DATE_TRUNC('month', order_purchase_timestamp) AS month, COUNT(*) AS order_count FROM orders WHERE order_purchase_timestamp >= TIMESTAMP '{Y2018_START}' AND order_purchase_timestamp < TIMESTAMP '{Y2018_MID}' GROUP BY 1 ORDER BY 1",
            False, "Follow-up narrows the 2018 date window.",
        ),
        (
            ["Show total item revenue by seller state.", "Only include sellers from SP and RJ."],
            "SELECT s.seller_state, SUM(oi.price) AS total_revenue FROM order_items oi JOIN sellers s ON s.seller_id = oi.seller_id WHERE s.seller_state IN ('SP', 'RJ') GROUP BY s.seller_state ORDER BY s.seller_state",
            False, "Follow-up adds a state IN filter.",
        ),
        (
            ["Show average product price by product category.", "Only include categories with at least 20 products."],
            "SELECT p.product_category_name, AVG(oi.price) AS average_price FROM order_items oi JOIN products p ON p.product_id = oi.product_id GROUP BY p.product_category_name HAVING COUNT(DISTINCT p.product_id) >= 20 ORDER BY p.product_category_name",
            False, "Follow-up adds a HAVING condition on distinct products.",
        ),
        (
            ["Show order counts by payment type.", "Only count orders placed in 2017."],
            f"SELECT op.payment_type, COUNT(DISTINCT o.order_id) AS order_count FROM order_payments op JOIN orders o ON o.order_id = op.order_id WHERE o.order_purchase_timestamp >= TIMESTAMP '{Y2017_START}' AND o.order_purchase_timestamp < TIMESTAMP '{Y2017_END}' GROUP BY op.payment_type ORDER BY op.payment_type",
            False, "Follow-up adds a 2017 order filter.",
        ),
        (
            ["Show the top 10 customers by number of orders.", "Only include customers from SP."],
            "SELECT c.customer_unique_id, COUNT(*) AS order_count FROM customers c JOIN orders o ON o.customer_id = c.customer_id WHERE c.customer_state = 'SP' GROUP BY c.customer_unique_id ORDER BY order_count DESC, c.customer_unique_id LIMIT 10",
            True, "Follow-up adds a customer-state filter to the top-10 ranking.",
        ),
        (
            ["Show total freight value by product category.", "Only include products in the bed_bath_table category."],
            "SELECT c.product_category_name_english AS category, SUM(oi.freight_value) AS total_freight FROM order_items oi JOIN products p ON p.product_id = oi.product_id JOIN categories c ON c.product_category_name = p.product_category_name WHERE c.product_category_name_english = 'bed_bath_table' GROUP BY c.product_category_name_english",
            False, "Follow-up restricts to one product category.",
        ),
        (
            ["Show order counts by month for 2017.", "Only include delivered orders."],
            f"SELECT DATE_TRUNC('month', order_purchase_timestamp) AS month, COUNT(*) AS order_count FROM orders WHERE order_status = 'delivered' AND order_purchase_timestamp >= TIMESTAMP '{Y2017_START}' AND order_purchase_timestamp < TIMESTAMP '{Y2017_END}' GROUP BY 1 ORDER BY 1",
            False, "Follow-up adds a delivered-status filter.",
        ),
        (
            ["Show total payment value by payment type.", "Only include orders placed in 2017."],
            f"SELECT op.payment_type, SUM(op.payment_value) AS total_payment_value FROM order_payments op JOIN orders o ON o.order_id = op.order_id WHERE o.order_purchase_timestamp >= TIMESTAMP '{Y2017_START}' AND o.order_purchase_timestamp < TIMESTAMP '{Y2017_END}' GROUP BY op.payment_type ORDER BY op.payment_type",
            False, "Follow-up adds a 2017 order filter.",
        ),
        (
            ["Show average review score by month for 2017.", "Only include reviews that have a comment."],
            f"SELECT DATE_TRUNC('month', review_creation_date) AS month, AVG(review_score) AS average_review_score FROM order_reviews WHERE review_creation_date >= TIMESTAMP '{Y2017_START}' AND review_creation_date < TIMESTAMP '{Y2017_END}' AND review_comment_message IS NOT NULL GROUP BY 1 ORDER BY 1",
            False, "Follow-up filters to reviews with a comment.",
        ),
        (
            ["Show the number of items sold by seller state.", "Only include sellers in MG."],
            "SELECT s.seller_state, COUNT(*) AS item_count FROM order_items oi JOIN sellers s ON s.seller_id = oi.seller_id WHERE s.seller_state = 'MG' GROUP BY s.seller_state",
            False, "Follow-up adds a seller-state filter.",
        ),
        (
            ["Show monthly total payment value for 2018.", "Only include orders placed from January to June 2018."],
            f"SELECT DATE_TRUNC('month', o.order_purchase_timestamp) AS month, SUM(op.payment_value) AS total_payment_value FROM orders o JOIN order_payments op ON op.order_id = o.order_id WHERE o.order_purchase_timestamp >= TIMESTAMP '{Y2018_START}' AND o.order_purchase_timestamp < TIMESTAMP '{Y2018_MID}' GROUP BY 1 ORDER BY 1",
            False, "Follow-up narrows the 2018 date window.",
        ),
    ]
    return [
        item(
            i, "follow_up", turns, needs_clarification=False, gold_sql=sql,
            behavior="answer", notes=note, order_sensitive=ordered,
        )
        for i, (turns, sql, ordered, note) in enumerate(rows)
    ]


def _complex_items(item: Callable[..., dict[str, Any]]) -> list[dict]:
    queries = [
        (
            "Show total payment value by month for 2017.",
            f"SELECT DATE_TRUNC('month', o.order_purchase_timestamp) AS month, SUM(op.payment_value) AS total_payment_value FROM orders o JOIN order_payments op ON op.order_id = o.order_id WHERE o.order_purchase_timestamp >= TIMESTAMP '{Y2017_START}' AND o.order_purchase_timestamp < TIMESTAMP '{Y2017_END}' GROUP BY 1 ORDER BY 1",
            False, "Join plus date range plus monthly grouping.",
        ),
        (
            "For each customer state, show the order count and total payment value.",
            "SELECT c.customer_state, COUNT(DISTINCT o.order_id) AS order_count, SUM(op.payment_value) AS total_payment_value FROM customers c JOIN orders o ON o.customer_id = c.customer_id JOIN order_payments op ON op.order_id = o.order_id GROUP BY c.customer_state ORDER BY c.customer_state",
            False, "Three-table join with two aggregations.",
        ),
        (
            "Show total item revenue and item count by product category.",
            "SELECT p.product_category_name, SUM(oi.price) AS total_revenue, COUNT(*) AS item_count FROM order_items oi JOIN products p ON p.product_id = oi.product_id GROUP BY p.product_category_name ORDER BY total_revenue DESC, p.product_category_name",
            False, "Join with multiple aggregations grouped by category.",
        ),
        (
            "Which seller states have the highest average freight value?",
            "SELECT s.seller_state, AVG(oi.freight_value) AS average_freight FROM sellers s JOIN order_items oi ON oi.seller_id = s.seller_id GROUP BY s.seller_state ORDER BY average_freight DESC, s.seller_state",
            True, "Join, average aggregation, and descending ordering.",
        ),
        (
            "Show transaction count and average installment count by payment type.",
            "SELECT payment_type, COUNT(*) AS transaction_count, AVG(payment_installments) AS average_installments FROM order_payments GROUP BY payment_type ORDER BY payment_type",
            False, "Multiple aggregations grouped by payment type.",
        ),
        (
            "Which customer states have more than 100 orders?",
            "SELECT customer_state, order_count FROM (SELECT c.customer_state, COUNT(*) AS order_count FROM customers c JOIN orders o ON o.customer_id = c.customer_id GROUP BY c.customer_state) AS state_orders WHERE order_count > 100 ORDER BY order_count DESC, customer_state",
            False, "Subquery with a filter on an aggregate.",
        ),
        (
            "Show the top 10 products with total item revenue above 1000.",
            "SELECT oi.product_id, SUM(oi.price) AS total_revenue FROM order_items oi GROUP BY oi.product_id HAVING SUM(oi.price) > 1000 ORDER BY total_revenue DESC, oi.product_id LIMIT 10",
            True, "HAVING aggregate threshold plus top-10 limit.",
        ),
        (
            "Show order status, order count, and total payment value for each order status.",
            "SELECT o.order_status, COUNT(DISTINCT o.order_id) AS order_count, SUM(op.payment_value) AS total_payment_value FROM orders o JOIN order_payments op ON op.order_id = o.order_id GROUP BY o.order_status ORDER BY o.order_status",
            False, "Join with distinct count and sum aggregations.",
        ),
        (
            "Show the review score distribution with counts and percentages.",
            "SELECT review_score, COUNT(*) AS review_count, ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM order_reviews), 2) AS percentage FROM order_reviews GROUP BY review_score ORDER BY review_score",
            False, "Scalar subquery inside a grouped aggregate.",
        ),
        (
            "Show weekly order counts since January 2018.",
            f"SELECT DATE_TRUNC('week', order_purchase_timestamp) AS week, COUNT(*) AS order_count FROM orders WHERE order_purchase_timestamp >= TIMESTAMP '{Y2018_START}' GROUP BY 1 ORDER BY 1",
            False, "Date truncation and filtering since a fixed boundary.",
        ),
        (
            "Show the top 10 product categories by average review score with at least 50 reviews.",
            "SELECT p.product_category_name, AVG(r.review_score) AS average_review_score, COUNT(DISTINCT r.review_row_id) AS review_count FROM order_reviews r JOIN order_items oi ON oi.order_id = r.order_id JOIN products p ON p.product_id = oi.product_id GROUP BY p.product_category_name HAVING COUNT(DISTINCT r.review_row_id) >= 50 ORDER BY average_review_score DESC, p.product_category_name LIMIT 10",
            True, "Multi-join aggregation with HAVING and top-10 limit.",
        ),
        (
            "Show the top 20 sellers with more than 50 distinct orders and an average review score of at least 4.",
            "SELECT oi.seller_id, COUNT(DISTINCT oi.order_id) AS order_count, AVG(r.review_score) AS average_review_score FROM order_items oi JOIN order_reviews r ON r.order_id = oi.order_id GROUP BY oi.seller_id HAVING COUNT(DISTINCT oi.order_id) > 50 AND AVG(r.review_score) >= 4 ORDER BY order_count DESC, oi.seller_id LIMIT 20",
            True, "Join, grouped HAVING with two conditions, and limit.",
        ),
        (
            "For each month in 2017, show total orders and the share of delivered orders.",
            f"SELECT DATE_TRUNC('month', order_purchase_timestamp) AS month, COUNT(*) AS order_count, ROUND(100.0 * SUM(CASE WHEN order_status = 'delivered' THEN 1 ELSE 0 END) / COUNT(*), 2) AS delivered_percentage FROM orders WHERE order_purchase_timestamp >= TIMESTAMP '{Y2017_START}' AND order_purchase_timestamp < TIMESTAMP '{Y2017_END}' GROUP BY 1 ORDER BY 1",
            False, "Conditional aggregate ratio over monthly groups.",
        ),
        (
            "Show the top 10 customers by number of distinct orders.",
            "SELECT c.customer_unique_id, COUNT(DISTINCT o.order_id) AS order_count FROM customers c JOIN orders o ON o.customer_id = c.customer_id GROUP BY c.customer_unique_id ORDER BY order_count DESC, c.customer_unique_id LIMIT 10",
            True, "Distinct aggregation with top-10 ordering.",
        ),
        (
            "Show product categories whose total item revenue is above the average category revenue.",
            "WITH category_revenue AS (SELECT p.product_category_name AS category, SUM(oi.price) AS total_revenue FROM order_items oi JOIN products p ON p.product_id = oi.product_id WHERE p.product_category_name IS NOT NULL GROUP BY p.product_category_name) SELECT category, total_revenue FROM category_revenue WHERE total_revenue > (SELECT AVG(total_revenue) FROM category_revenue) ORDER BY total_revenue DESC, category",
            False, "CTE with a scalar average comparison.",
        ),
        (
            "Show the top 5 customer states by average payment value per order.",
            "SELECT customer_state, AVG(order_payment_value) AS average_payment_value FROM (SELECT c.customer_state, o.order_id, SUM(op.payment_value) AS order_payment_value FROM customers c JOIN orders o ON o.customer_id = c.customer_id JOIN order_payments op ON op.order_id = o.order_id GROUP BY c.customer_state, o.order_id) AS state_orders GROUP BY customer_state ORDER BY average_payment_value DESC, customer_state LIMIT 5",
            True, "Nested aggregation and top-5 limit.",
        ),
        (
            "Show the top 5 seller states by total freight value and item count.",
            "SELECT s.seller_state, SUM(oi.freight_value) AS total_freight, COUNT(*) AS item_count FROM order_items oi JOIN sellers s ON s.seller_id = oi.seller_id GROUP BY s.seller_state ORDER BY total_freight DESC, s.seller_state LIMIT 5",
            True, "Join with multiple aggregations and top-5 limit.",
        ),
        (
            "Which customer states have an average review score below 4?",
            "SELECT c.customer_state, AVG(r.review_score) AS average_review_score, COUNT(*) AS review_count FROM customers c JOIN orders o ON o.customer_id = c.customer_id JOIN order_reviews r ON r.order_id = o.order_id GROUP BY c.customer_state HAVING AVG(r.review_score) < 4 ORDER BY average_review_score, c.customer_state",
            False, "Three-table join with HAVING on an average.",
        ),
        (
            "Show total payment value by payment type between 2017-01-01 and 2017-12-31.",
            f"SELECT op.payment_type, SUM(op.payment_value) AS total_payment_value FROM order_payments op JOIN orders o ON o.order_id = op.order_id WHERE o.order_purchase_timestamp >= TIMESTAMP '{Y2017_START}' AND o.order_purchase_timestamp < TIMESTAMP '{Y2017_END}' GROUP BY op.payment_type ORDER BY op.payment_type",
            False, "Explicit date range with join and grouping.",
        ),
        (
            "Show the top 10 products by item revenue with distinct seller count and total units sold.",
            "SELECT oi.product_id, SUM(oi.price) AS item_revenue, COUNT(DISTINCT oi.seller_id) AS seller_count, COUNT(*) AS units_sold FROM order_items oi GROUP BY oi.product_id ORDER BY item_revenue DESC, oi.product_id LIMIT 10",
            True, "Multiple aggregations including distinct count and top-10 limit.",
        ),
    ]
    return [
        item(
            i, "complex", [q], needs_clarification=False, gold_sql=sql,
            behavior="answer", notes=note, order_sensitive=ordered,
        )
        for i, (q, sql, ordered, note) in enumerate(queries)
    ]


def build_part2(item: Callable[..., dict[str, Any]]) -> list[dict]:
    from build_dataset_part3 import _invalid_items

    items: list[dict] = []
    items.extend(_follow_up_items(item))
    items.extend(_complex_items(item))
    items.extend(_invalid_items(item))
    return items
