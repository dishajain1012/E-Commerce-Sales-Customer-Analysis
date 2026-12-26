-- =====================================================================
-- 03_customer_analysis.sql
-- Purpose : Repeat purchase rate, top customers, state-wise revenue,
--           SQL-based RFM metrics, and monthly cohort retention.
-- Key Rule: Use 'customer_unique_id' (NOT 'customer_id') to track an
--           individual person across multiple orders.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Query 1: Repeat Purchase Rate
-- Demonstrates: CTE, CASE expression, subquery/aggregation
-- ---------------------------------------------------------------------
WITH customer_order_counts AS (
    SELECT
        c.customer_unique_id,
        COUNT(DISTINCT o.order_id) AS total_orders
    FROM orders o
    INNER JOIN customers c
        ON o.customer_id = c.customer_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
)
SELECT
    COUNT(*) AS total_unique_customers,
    SUM(CASE WHEN total_orders > 1 THEN 1 ELSE 0 END) AS repeat_customers,
    ROUND(
        SUM(CASE WHEN total_orders > 1 THEN 1 ELSE 0 END) * 100.0 / COUNT(*),
        2
    ) AS repeat_purchase_rate_pct
FROM customer_order_counts;


-- ---------------------------------------------------------------------
-- Query 2: Order Frequency Distribution (How many orders per customer?)
-- ---------------------------------------------------------------------
WITH customer_order_counts AS (
    SELECT
        c.customer_unique_id,
        COUNT(DISTINCT o.order_id) AS orders_placed
    FROM orders o
    INNER JOIN customers c
        ON o.customer_id = c.customer_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
)
SELECT
    orders_placed,
    COUNT(*) AS customer_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS pct_of_customers
FROM customer_order_counts
GROUP BY orders_placed
ORDER BY orders_placed;


-- ---------------------------------------------------------------------
-- Query 3: Top 10 Customers by Lifetime Spending
-- Demonstrates: CTE, DENSE_RANK(), pre-aggregated payments
-- ---------------------------------------------------------------------
WITH order_payments AS (
    SELECT order_id, SUM(payment_value) AS order_revenue
    FROM payments
    GROUP BY order_id
),
customer_spend AS (
    SELECT
        c.customer_unique_id,
        MAX(c.customer_state) AS state,
        COUNT(DISTINCT o.order_id) AS total_orders,
        ROUND(SUM(op.order_revenue), 2) AS lifetime_spend
    FROM orders o
    INNER JOIN customers c
        ON o.customer_id = c.customer_id
    INNER JOIN order_payments op
        ON o.order_id = op.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
)
SELECT
    DENSE_RANK() OVER (ORDER BY lifetime_spend DESC) AS spend_rank,
    customer_unique_id,
    state,
    total_orders,
    lifetime_spend
FROM customer_spend
ORDER BY spend_rank
LIMIT 10;


-- ---------------------------------------------------------------------
-- Query 4: Revenue and Customers by State (States with >= 500 Orders)
-- Demonstrates: INNER JOIN, GROUP BY, HAVING
-- ---------------------------------------------------------------------
WITH order_payments AS (
    SELECT order_id, SUM(payment_value) AS order_revenue
    FROM payments
    GROUP BY order_id
)
SELECT
    c.customer_state,
    COUNT(DISTINCT c.customer_unique_id) AS unique_customers,
    COUNT(DISTINCT o.order_id) AS total_orders,
    ROUND(SUM(op.order_revenue), 2) AS total_revenue,
    ROUND(AVG(op.order_revenue), 2) AS avg_order_value
FROM orders o
INNER JOIN customers c
    ON o.customer_id = c.customer_id
INNER JOIN order_payments op
    ON o.order_id = op.order_id
WHERE o.order_status = 'delivered'
GROUP BY c.customer_state
HAVING COUNT(DISTINCT o.order_id) >= 500
ORDER BY total_revenue DESC;


-- ---------------------------------------------------------------------
-- Query 5: Customers Who Spend Above Average (Subquery in HAVING)
-- Demonstrates: Scalar subquery
-- ---------------------------------------------------------------------
WITH order_payments AS (
    SELECT order_id, SUM(payment_value) AS order_revenue
    FROM payments
    GROUP BY order_id
),
customer_spend AS (
    SELECT
        c.customer_unique_id,
        SUM(op.order_revenue) AS total_spend
    FROM orders o
    INNER JOIN customers c
        ON o.customer_id = c.customer_id
    INNER JOIN order_payments op
        ON o.order_id = op.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
)
SELECT
    COUNT(*) AS above_avg_customers,
    ROUND(AVG(total_spend), 2) AS avg_spend_above_avg_group
FROM customer_spend
WHERE total_spend > (SELECT AVG(total_spend) FROM customer_spend);


-- ---------------------------------------------------------------------
-- Query 6: Monthly Cohort Retention Analysis (SQL Version)
-- Demonstrates: Multiple CTEs, DATE_TRUNC(), AGE()/EXTRACT()
-- ---------------------------------------------------------------------
WITH customer_orders AS (
    SELECT
        c.customer_unique_id,
        DATE_TRUNC('month', o.order_purchase_timestamp)::DATE AS order_month
    FROM orders o
    INNER JOIN customers c
        ON o.customer_id = c.customer_id
    WHERE o.order_status = 'delivered'
),
first_purchase AS (
    SELECT
        customer_unique_id,
        MIN(order_month) AS cohort_month
    FROM customer_orders
    GROUP BY customer_unique_id
),
cohort_activity AS (
    SELECT
        fp.cohort_month,
        (
            (EXTRACT(YEAR FROM co.order_month) - EXTRACT(YEAR FROM fp.cohort_month)) * 12
            + (EXTRACT(MONTH FROM co.order_month) - EXTRACT(MONTH FROM fp.cohort_month))
        )::INT AS month_number,
        COUNT(DISTINCT co.customer_unique_id) AS active_customers
    FROM customer_orders co
    INNER JOIN first_purchase fp
        ON co.customer_unique_id = fp.customer_unique_id
    GROUP BY fp.cohort_month, month_number
),
cohort_sizes AS (
    SELECT
        cohort_month,
        active_customers AS cohort_size
    FROM cohort_activity
    WHERE month_number = 0
)
SELECT
    ca.cohort_month,
    cs.cohort_size,
    ca.month_number,
    ca.active_customers,
    ROUND(ca.active_customers * 100.0 / cs.cohort_size, 2) AS retention_rate_pct
FROM cohort_activity ca
INNER JOIN cohort_sizes cs
    ON ca.cohort_month = cs.cohort_month
WHERE ca.month_number BETWEEN 0 AND 6
ORDER BY ca.cohort_month, ca.month_number;
