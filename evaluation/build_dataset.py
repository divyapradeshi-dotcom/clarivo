"""Build the Phase 13 labeled evaluation dataset (120 items, 6 balanced categories).

Gold SQL is hand-written for the real ``public`` schema in ``database/schema.sql``.
The evaluation date is fixed at ``EVAL_TODAY``. For PostgreSQL date semantics used by
the production DateResolver:

* ``last 30 days`` at 2018-10-17 -> [2018-09-17, 2018-10-18)
* ``in 2017`` -> [2017-01-01, 2018-01-01)
* ``from 2017-01-01 to 2017-12-31`` -> [2017-01-01, 2018-01-01)
"""

from __future__ import annotations

import json
from pathlib import Path


EVAL_TODAY = "2018-10-17"
OUT = Path(__file__).with_name("dataset.json")
CATEGORIES = ("clear", "ambiguous", "incomplete", "follow_up", "complex", "invalid")
PREFIX = {
    "clear": "clr",
    "ambiguous": "amb",
    "incomplete": "inc",
    "follow_up": "fol",
    "complex": "cpx",
    "invalid": "inv",
}

LAST30_START = "2018-09-17"
LAST30_END = "2018-10-18"
Y2017_START = "2017-01-01"
Y2017_END = "2018-01-01"
Y2018_START = "2018-01-01"
Y2018_MID = "2018-07-01"


def _item(
    index: int,
    category: str,
    turns: list[str],
    *,
    needs_clarification: bool,
    slots: list[str] | None = None,
    answers: dict[str, str] | None = None,
    gold_sql: str | None = None,
    behavior: str = "answer",
    notes: str = "",
    order_sensitive: bool = False,
    invalid_kind: str | None = None,
) -> dict:
    return {
        "id": f"{PREFIX[category]}-{index + 1:03d}",
        "category": category,
        "conversation_turns": turns,
        "needs_clarification": needs_clarification,
        "expected_clarification_slots": list(slots or []),
        "simulated_user_answers": dict(answers or {}),
        "gold_sql": gold_sql,
        "expected_behavior": behavior,
        "notes": notes,
        "order_sensitive": bool(order_sensitive),
        "invalid_kind": invalid_kind,
        "split": "dev" if index < 6 else "test",
    }


def _clear_items() -> list[dict]:
    rows = [
        ("How many orders are there?", "SELECT COUNT(*) AS order_count FROM orders", False),
        ("What is the total payment value collected?", "SELECT SUM(payment_value) AS total_payment_value FROM order_payments", False),
        ("Show the total payment value by payment type.", "SELECT payment_type, SUM(payment_value) AS total_payment_value FROM order_payments GROUP BY payment_type ORDER BY payment_type", False),
        (
            "List the top 10 customers by number of orders.",
            "SELECT c.customer_unique_id, COUNT(*) AS order_count FROM customers c JOIN orders o ON o.customer_id = c.customer_id GROUP BY c.customer_unique_id ORDER BY order_count DESC, c.customer_unique_id LIMIT 10",
            True,
        ),
        ("What is the average review score?", "SELECT AVG(review_score) AS average_review_score FROM order_reviews", False),
        ("Show 10 sellers and their cities.", "SELECT seller_id, seller_city, seller_state FROM sellers ORDER BY seller_id LIMIT 10", False),
        ("How many delivered orders are there?", "SELECT COUNT(*) AS delivered_orders FROM orders WHERE order_status = 'delivered'", False),
        ("How many products are listed?", "SELECT COUNT(*) AS product_count FROM products", False),
        (
            "Show the 10 highest-priced order items.",
            "SELECT order_id, order_item_id, price, freight_value FROM order_items ORDER BY price DESC, order_id, order_item_id LIMIT 10",
            True,
        ),
        ("What is the total freight value?", "SELECT SUM(freight_value) AS total_freight FROM order_items", False),
        ("How many customers are in Sao Paulo?", "SELECT COUNT(*) AS customer_count FROM customers WHERE lower(customer_city) = 'sao paulo'", False),
        ("How many payments were made with each payment type?", "SELECT payment_type, COUNT(*) AS payment_count FROM order_payments GROUP BY payment_type ORDER BY payment_type", False),
        (
            "Show the average product weight by product category.",
            "SELECT product_category_name, AVG(product_weight_g) AS average_weight_g FROM products WHERE product_category_name IS NOT NULL GROUP BY product_category_name ORDER BY product_category_name",
            False,
        ),
        ("How many canceled orders are there?", "SELECT COUNT(*) AS canceled_orders FROM orders WHERE lower(order_status) = 'canceled'", False),
        (
            "Show the 10 latest delivered orders.",
            "SELECT order_id, order_delivered_customer_date FROM orders WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL ORDER BY order_delivered_customer_date DESC, order_id LIMIT 10",
            True,
        ),
        ("How many sellers are in Minas Gerais?", "SELECT COUNT(*) AS seller_count FROM sellers WHERE upper(seller_state) = 'MG'", False),
        ("What is the average order item price?", "SELECT AVG(price) AS average_price FROM order_items", False),
        (
            "Show 10 customers in Rio de Janeiro.",
            "SELECT customer_id, customer_unique_id FROM customers WHERE lower(customer_city) = 'rio de janeiro' ORDER BY customer_id LIMIT 10",
            False,
        ),
        ("How many reviews have a score of 5?", "SELECT COUNT(*) AS five_star_reviews FROM order_reviews WHERE review_score = 5", False),
        (
            "How many orders were placed in the last 30 days?",
            f"SELECT COUNT(*) AS order_count FROM orders WHERE order_purchase_timestamp >= TIMESTAMP '{LAST30_START}' AND order_purchase_timestamp < TIMESTAMP '{LAST30_END}'",
            False,
        ),
    ]
    return [
        _item(
            i, "clear", [q], needs_clarification=False, gold_sql=sql,
            behavior="answer", notes="Fully specified single-turn question.",
            order_sensitive=ordered,
        )
        for i, (q, sql, ordered) in enumerate(rows)
    ]


def _ambiguous_items() -> list[dict]:
    rows = [
        (
            "Show me the sales performance.", "metric", "total revenue",
            "SELECT SUM(payment_value) AS total_revenue FROM order_payments", False,
            "Metric is ambiguous; simulated answer selects total revenue.",
        ),
        (
            "Who are our best customers?", "metric", "total revenue",
            "SELECT c.customer_unique_id, SUM(op.payment_value) AS total_revenue FROM customers c JOIN orders o ON o.customer_id = c.customer_id JOIN order_payments op ON op.order_id = o.order_id GROUP BY c.customer_unique_id ORDER BY total_revenue DESC, c.customer_unique_id LIMIT 10",
            True, "Best customers defined by simulated answer as top total revenue.",
        ),
        (
            "Which product categories do well?", "metric", "total revenue",
            "SELECT p.product_category_name, SUM(oi.price) AS total_revenue FROM order_items oi JOIN products p ON p.product_id = oi.product_id GROUP BY p.product_category_name ORDER BY total_revenue DESC, p.product_category_name LIMIT 10",
            True, "Do well resolved to top categories by item revenue.",
        ),
        (
            "Show recent orders.", "time_range", "last 30 days",
            f"SELECT order_id, order_status, order_purchase_timestamp FROM orders WHERE order_purchase_timestamp >= TIMESTAMP '{LAST30_START}' AND order_purchase_timestamp < TIMESTAMP '{LAST30_END}' ORDER BY order_purchase_timestamp DESC, order_id LIMIT 20",
            True, "Recent resolved to last 30 days at the fixed evaluation date.",
        ),
        (
            "Compare sales by payment type.", "metric", "total payment value",
            "SELECT payment_type, SUM(payment_value) AS total_payment_value FROM order_payments GROUP BY payment_type ORDER BY payment_type",
            False, "Sales resolved to total payment value.",
        ),
        (
            "Who are the top sellers?", "metric", "total revenue",
            "SELECT s.seller_id, SUM(oi.price) AS total_revenue FROM sellers s JOIN order_items oi ON oi.seller_id = s.seller_id GROUP BY s.seller_id ORDER BY total_revenue DESC, s.seller_id LIMIT 10",
            True, "Top sellers ranked by item revenue.",
        ),
        (
            "Show customer activity.", "metric", "order count",
            "SELECT c.customer_unique_id, COUNT(*) AS order_count FROM customers c JOIN orders o ON o.customer_id = c.customer_id GROUP BY c.customer_unique_id ORDER BY order_count DESC, c.customer_unique_id LIMIT 10",
            True, "Activity resolved to order count per customer.",
        ),
        (
            "How are deliveries performing?", "metric", "average delivery days",
            "SELECT AVG(EXTRACT(EPOCH FROM (order_delivered_customer_date - order_purchase_timestamp)) / 86400.0) AS average_delivery_days FROM orders WHERE order_delivered_customer_date IS NOT NULL",
            False, "Delivery performance resolved to average delivery time in days.",
        ),
        (
            "Show product quality.", "metric", "average review score",
            "SELECT p.product_category_name, AVG(r.review_score) AS average_review_score FROM order_reviews r JOIN order_items oi ON oi.order_id = r.order_id JOIN products p ON p.product_id = oi.product_id GROUP BY p.product_category_name ORDER BY p.product_category_name",
            False, "Product quality resolved to average review score by category.",
        ),
        (
            "Which customer states matter most?", "metric", "order count",
            "SELECT c.customer_state, COUNT(*) AS order_count FROM customers c JOIN orders o ON o.customer_id = c.customer_id GROUP BY c.customer_state ORDER BY order_count DESC, c.customer_state LIMIT 10",
            True, "Matter most resolved to top states by order count.",
        ),
        (
            "Show monthly business performance.", "metric", "total revenue",
            "SELECT DATE_TRUNC('month', o.order_purchase_timestamp) AS month, SUM(op.payment_value) AS total_revenue FROM orders o JOIN order_payments op ON op.order_id = o.order_id GROUP BY 1 ORDER BY 1",
            False, "Monthly performance resolved to monthly total payment value.",
        ),
        (
            "Show shipping efficiency by seller state.", "metric", "average freight value",
            "SELECT s.seller_state, AVG(oi.freight_value) AS average_freight_value FROM sellers s JOIN order_items oi ON oi.seller_id = s.seller_id GROUP BY s.seller_state ORDER BY s.seller_state",
            False, "Shipping efficiency resolved to average freight value by seller state.",
        ),
        (
            "Compare sellers.", "metric", "order count",
            "SELECT oi.seller_id, COUNT(DISTINCT oi.order_id) AS order_count FROM order_items oi GROUP BY oi.seller_id ORDER BY order_count DESC, oi.seller_id LIMIT 10",
            True, "Seller comparison resolved to top sellers by distinct order count.",
        ),
        (
            "Show the most popular products.", "metric", "units sold",
            "SELECT oi.product_id, COUNT(*) AS units_sold FROM order_items oi GROUP BY oi.product_id ORDER BY units_sold DESC, oi.product_id LIMIT 10",
            True, "Popularity resolved to units sold.",
        ),
        (
            "Show customer satisfaction over time.", "metric", "average review score",
            "SELECT DATE_TRUNC('month', review_creation_date) AS month, AVG(review_score) AS average_review_score FROM order_reviews WHERE review_creation_date IS NOT NULL GROUP BY 1 ORDER BY 1",
            False, "Satisfaction resolved to average review score by month.",
        ),
        (
            "Show order trends.", "metric", "order count",
            "SELECT DATE_TRUNC('month', order_purchase_timestamp) AS month, COUNT(*) AS order_count FROM orders GROUP BY 1 ORDER BY 1",
            False, "Order trends resolved to monthly order counts.",
        ),
        (
            "Which payment types are best?", "metric", "total payment value",
            "SELECT payment_type, SUM(payment_value) AS total_payment_value FROM order_payments GROUP BY payment_type ORDER BY total_payment_value DESC, payment_type",
            False, "'Best' payment types resolved to total payment value.",
        ),
        (
            "How is the business doing in 2017?", "metric", "total revenue",
            f"SELECT SUM(op.payment_value) AS total_revenue FROM orders o JOIN order_payments op ON op.order_id = o.order_id WHERE o.order_purchase_timestamp >= TIMESTAMP '{Y2017_START}' AND o.order_purchase_timestamp < TIMESTAMP '{Y2017_END}'",
            False, "Performance in 2017 resolved to total payment value.",
        ),
        (
            "Show me the top products.", "metric", "total revenue",
            "SELECT oi.product_id, SUM(oi.price) AS total_revenue FROM order_items oi GROUP BY oi.product_id ORDER BY total_revenue DESC, oi.product_id LIMIT 10",
            True, "Top products ranked by item revenue.",
        ),
        (
            "Which customer regions perform best?", "metric", "total revenue",
            "SELECT c.customer_state, SUM(op.payment_value) AS total_revenue FROM customers c JOIN orders o ON o.customer_id = c.customer_id JOIN order_payments op ON op.order_id = o.order_id GROUP BY c.customer_state ORDER BY total_revenue DESC, c.customer_state LIMIT 10",
            True, "Regions ranked by total payment value.",
        ),
    ]
    return [
        _item(
            i, "ambiguous", [q], needs_clarification=True, slots=[slot],
            answers={slot: answer}, gold_sql=sql, behavior="clarify_then_answer",
            notes=note, order_sensitive=ordered,
        )
        for i, (q, slot, answer, sql, ordered, note) in enumerate(rows)
    ]


def _incomplete_items() -> list[dict]:
    rows = [
        (
            "Show the totals by customer state.", "metric", "total payment value",
            "SELECT c.customer_state, SUM(op.payment_value) AS total_payment_value FROM customers c JOIN orders o ON o.customer_id = c.customer_id JOIN order_payments op ON op.order_id = o.order_id GROUP BY c.customer_state ORDER BY c.customer_state",
            False, "Missing metric; answer provides total payment value.",
        ),
        (
            "Show the top 10 sellers.", "metric", "total revenue",
            "SELECT s.seller_id, SUM(oi.price) AS total_revenue FROM sellers s JOIN order_items oi ON oi.seller_id = s.seller_id GROUP BY s.seller_id ORDER BY total_revenue DESC, s.seller_id LIMIT 10",
            True, "Missing ranking metric; answer provides total revenue.",
        ),
        (
            "Show total payment value by payment type for the selected period.", "time_range", "last 30 days",
            f"SELECT op.payment_type, SUM(op.payment_value) AS total_payment_value FROM order_payments op JOIN orders o ON o.order_id = op.order_id WHERE o.order_purchase_timestamp >= TIMESTAMP '{LAST30_START}' AND o.order_purchase_timestamp < TIMESTAMP '{LAST30_END}' GROUP BY op.payment_type ORDER BY op.payment_type",
            False, "Missing time period; answer provides last 30 days.",
        ),
        (
            "Show order counts by customer state for the selected period.", "time_range", "last 30 days",
            f"SELECT c.customer_state, COUNT(*) AS order_count FROM orders o JOIN customers c ON c.customer_id = o.customer_id WHERE o.order_purchase_timestamp >= TIMESTAMP '{LAST30_START}' AND o.order_purchase_timestamp < TIMESTAMP '{LAST30_END}' GROUP BY c.customer_state ORDER BY c.customer_state",
            False, "Missing time period; answer provides last 30 days.",
        ),
        (
            "Show the average for each product category.", "metric", "average product price",
            "SELECT p.product_category_name, AVG(oi.price) AS average_price FROM order_items oi JOIN products p ON p.product_id = oi.product_id GROUP BY p.product_category_name ORDER BY p.product_category_name",
            False, "Missing metric; answer provides average product price.",
        ),
        (
            "Show the total by seller state.", "metric", "total freight value",
            "SELECT s.seller_state, SUM(oi.freight_value) AS total_freight FROM order_items oi JOIN sellers s ON s.seller_id = oi.seller_id GROUP BY s.seller_state ORDER BY s.seller_state",
            False, "Missing metric; answer provides total freight value.",
        ),
        (
            "Show review counts by score for the selected period.", "time_range", "from 2017-01-01 to 2017-12-31",
            f"SELECT review_score, COUNT(*) AS review_count FROM order_reviews WHERE review_creation_date >= TIMESTAMP '{Y2017_START}' AND review_creation_date < TIMESTAMP '{Y2017_END}' GROUP BY review_score ORDER BY review_score",
            False, "Missing time period; answer provides a 2017 date range.",
        ),
        (
            "Show the top 10 products.", "metric", "units sold",
            "SELECT oi.product_id, COUNT(*) AS units_sold FROM order_items oi GROUP BY oi.product_id ORDER BY units_sold DESC, oi.product_id LIMIT 10",
            True, "Missing ranking metric; answer provides units sold.",
        ),
        (
            "Show monthly order counts for the selected year.", "time_range", "2017",
            f"SELECT DATE_TRUNC('month', order_purchase_timestamp) AS month, COUNT(*) AS order_count FROM orders WHERE order_purchase_timestamp >= TIMESTAMP '{Y2017_START}' AND order_purchase_timestamp < TIMESTAMP '{Y2017_END}' GROUP BY 1 ORDER BY 1",
            False, "Missing year; answer provides 2017.",
        ),
        (
            "Show a summary by customer state.", "metric", "customer count",
            "SELECT customer_state, COUNT(*) AS customer_count FROM customers GROUP BY customer_state ORDER BY customer_state",
            False, "Missing summary metric; answer provides customer count.",
        ),
        (
            "Show total payment value by payment type for the selected year.", "time_range", "2017",
            f"SELECT op.payment_type, SUM(op.payment_value) AS total_payment_value FROM order_payments op JOIN orders o ON o.order_id = op.order_id WHERE o.order_purchase_timestamp >= TIMESTAMP '{Y2017_START}' AND o.order_purchase_timestamp < TIMESTAMP '{Y2017_END}' GROUP BY op.payment_type ORDER BY op.payment_type",
            False, "Missing year; answer provides 2017.",
        ),
        (
            "Show the top 5 product categories.", "metric", "item revenue",
            "SELECT p.product_category_name, SUM(oi.price) AS item_revenue FROM order_items oi JOIN products p ON p.product_id = oi.product_id GROUP BY p.product_category_name ORDER BY item_revenue DESC, p.product_category_name LIMIT 5",
            True, "Missing ranking metric; answer provides item revenue.",
        ),
        (
            "Show freight totals by seller state for the selected year.", "time_range", "2017",
            f"SELECT s.seller_state, SUM(oi.freight_value) AS total_freight FROM order_items oi JOIN sellers s ON s.seller_id = oi.seller_id JOIN orders o ON o.order_id = oi.order_id WHERE o.order_purchase_timestamp >= TIMESTAMP '{Y2017_START}' AND o.order_purchase_timestamp < TIMESTAMP '{Y2017_END}' GROUP BY s.seller_state ORDER BY s.seller_state",
            False, "Missing year; answer provides 2017.",
        ),
        (
            "Show average review scores by month for the selected period.", "time_range", "from 2017-01-01 to 2017-12-31",
            f"SELECT DATE_TRUNC('month', review_creation_date) AS month, AVG(review_score) AS average_review_score FROM order_reviews WHERE review_creation_date >= TIMESTAMP '{Y2017_START}' AND review_creation_date < TIMESTAMP '{Y2017_END}' GROUP BY 1 ORDER BY 1",
            False, "Missing time period; answer provides a 2017 date range.",
        ),
        (
            "Show order counts by status for the selected period.", "time_range", "from 2017-01-01 to 2017-12-31",
            f"SELECT order_status, COUNT(*) AS order_count FROM orders WHERE order_purchase_timestamp >= TIMESTAMP '{Y2017_START}' AND order_purchase_timestamp < TIMESTAMP '{Y2017_END}' GROUP BY order_status ORDER BY order_status",
            False, "Missing time period; answer provides a 2017 date range.",
        ),
        (
            "Show the total payment value grouped by the selected dimension.", "grouping", "by payment type",
            "SELECT payment_type, SUM(payment_value) AS total_payment_value FROM order_payments GROUP BY payment_type ORDER BY payment_type",
            False, "Missing grouping; answer provides payment type.",
        ),
        (
            "Show the top 10 sellers by total item revenue for the selected month.", "time_range", "from 2018-01-01 to 2018-01-31",
            f"SELECT oi.seller_id, SUM(oi.price) AS item_revenue FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE o.order_purchase_timestamp >= TIMESTAMP '{Y2018_START}' AND o.order_purchase_timestamp < TIMESTAMP '2018-02-01' GROUP BY oi.seller_id ORDER BY item_revenue DESC, oi.seller_id LIMIT 10",
            True, "Missing month; answer provides January 2018.",
        ),
        (
            "Show the number of orders by month for the selected period.", "time_range", "last 30 days",
            f"SELECT DATE_TRUNC('month', order_purchase_timestamp) AS month, COUNT(*) AS order_count FROM orders WHERE order_purchase_timestamp >= TIMESTAMP '{LAST30_START}' AND order_purchase_timestamp < TIMESTAMP '{LAST30_END}' GROUP BY 1 ORDER BY 1",
            False, "Missing time period; answer provides last 30 days.",
        ),
        (
            "Show total item revenue by customer state for the selected year.", "time_range", "2017",
            f"SELECT c.customer_state, SUM(oi.price) AS total_revenue FROM order_items oi JOIN orders o ON o.order_id = oi.order_id JOIN customers c ON c.customer_id = o.customer_id WHERE o.order_purchase_timestamp >= TIMESTAMP '{Y2017_START}' AND o.order_purchase_timestamp < TIMESTAMP '{Y2017_END}' GROUP BY c.customer_state ORDER BY c.customer_state",
            False, "Missing year; answer provides 2017.",
        ),
        (
            "Show the total by product category.", "metric", "total item revenue",
            "SELECT p.product_category_name, SUM(oi.price) AS total_revenue FROM order_items oi JOIN products p ON p.product_id = oi.product_id GROUP BY p.product_category_name ORDER BY p.product_category_name",
            False, "Missing metric; answer provides total item revenue.",
        ),
    ]
    return [
        _item(
            i, "incomplete", [q], needs_clarification=True, slots=[slot],
            answers={slot: answer}, gold_sql=sql, behavior="clarify_then_answer",
            notes=note, order_sensitive=ordered,
        )
        for i, (q, slot, answer, sql, ordered, note) in enumerate(rows)
    ]


def build() -> list[dict]:
    items: list[dict] = []
    items.extend(_clear_items())
    items.extend(_ambiguous_items())
    items.extend(_incomplete_items())
    from build_dataset_part2 import build_part2

    items.extend(build_part2(_item))
    return items


def main() -> None:
    items = build()
    if len(items) != 120:
        raise RuntimeError(f"Expected 120 items, got {len(items)}")
    counts = {category: sum(x["category"] == category for x in items) for category in CATEGORIES}
    payload = {
        "evaluation_date": EVAL_TODAY,
        "split_counts": {
            "dev": sum(x["split"] == "dev" for x in items),
            "test": sum(x["split"] == "test" for x in items),
        },
        "category_counts": counts,
        "items": items,
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(items)} items to {OUT}")


if __name__ == "__main__":
    main()
