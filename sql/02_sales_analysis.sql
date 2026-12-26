-- =====================================================================
-- 02_sales_analysis.sql
-- Purpose : Revenue, order volume, AOV, month-over-month growth, and
--           payment method performance for delivered orders.
-- Key Rule: Always aggregate 'payments' to order_id inside a CTE before
--           joining to 'orders' to prevent duplicate counting when an
--           order has multiple payment rows (e.g., voucher + card).
-- =====================================================================

-- ---------------------------------------------------------------------
-- Query 1: Overall Executive Sales KPIs
-- Demonstrates: CTE, INNER JOIN, aggregation
-- ---------------------------------------------------------------------
WITH order_payments AS (
    SELECT
        order_id,
        SUM(payment_value) AS order_revenue
    FROM payments
    GROUP BY order_id
)
SELECT
    COUNT(DISTINCT o.order_id) AS total_delivered_orders,
    COUNT(DISTINCT c.customer_unique_id) AS total_unique_customers,
    ROUND(SUM(op.order_revenue), 2) AS total_revenue,
    ROUND(AVG(op.order_revenue), 2) AS avg_order_value
FROM orders o
INNER JOIN order_payments op
    ON o.order_id = op.order_id
INNER JOIN customers c
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'delivered';


-- ---------------------------------------------------------------------
-- Query 2: Monthly Revenue, Orders, AOV, and MoM Growth %
-- Demonstrates: CTE, LAG() window function, RANK() window function
-- ---------------------------------------------------------------------
WITH order_payments AS (
    SELECT
        order_id,
        SUM(payment_value) AS order_revenue
    FROM payments
    GROUP BY order_id
),
monthly_sales AS (
    SELECT
        o.order_month,
        COUNT(DISTINCT o.order_id) AS total_orders,
        ROUND(SUM(op.order_revenue), 2) AS monthly_revenue,
        ROUND(AVG(op.order_revenue), 2) AS avg_order_value
    FROM orders o
    INNER JOIN order_payments op
        ON o.order_id = op.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY o.order_month
)
SELECT
    order_month,
    total_orders,
    monthly_revenue,
    avg_order_value,
    LAG(monthly_revenue) OVER (ORDER BY order_month) AS prev_month_revenue,
    ROUND(
        ((monthly_revenue - LAG(monthly_revenue) OVER (ORDER BY order_month))
         / NULLIF(LAG(monthly_revenue) OVER (ORDER BY order_month), 0)) * 100,
        2
    ) AS mom_growth_pct,
    RANK() OVER (ORDER BY monthly_revenue DESC) AS revenue_rank
FROM monthly_sales
ORDER BY order_month;


-- ---------------------------------------------------------------------
-- Query 3: Top 5 Highest Revenue Months (Subquery)
-- Demonstrates: Subquery in FROM clause
-- ---------------------------------------------------------------------
SELECT
    order_month,
    monthly_revenue,
    total_orders
FROM (
    SELECT
        o.order_month,
        COUNT(DISTINCT o.order_id) AS total_orders,
        ROUND(SUM(op.order_revenue), 2) AS monthly_revenue
    FROM orders o
    INNER JOIN (
        SELECT order_id, SUM(payment_value) AS order_revenue
        FROM payments
        GROUP BY order_id
    ) op
        ON o.order_id = op.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY o.order_month
) AS monthly_summary
ORDER BY monthly_revenue DESC
LIMIT 5;


-- ---------------------------------------------------------------------
-- Query 4: Order Status Breakdown (All Orders)
-- Demonstrates: GROUP BY, window SUM() for percentage share
-- ---------------------------------------------------------------------
SELECT
    order_status,
    COUNT(*) AS order_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS pct_of_orders
FROM orders
GROUP BY order_status
ORDER BY order_count DESC;


-- ---------------------------------------------------------------------
-- Query 5: Payment Type Analysis & Average Installments
-- Demonstrates: INNER JOIN, GROUP BY, HAVING
-- ---------------------------------------------------------------------
SELECT
    p.payment_type,
    COUNT(DISTINCT p.order_id) AS orders_using_type,
    ROUND(SUM(p.payment_value), 2) AS total_payment_value,
    ROUND(AVG(p.payment_value), 2) AS avg_payment_value,
    ROUND(AVG(p.payment_installments), 2) AS avg_installments
FROM payments p
INNER JOIN orders o
    ON p.order_id = o.order_id
WHERE o.order_status = 'delivered'
GROUP BY p.payment_type
HAVING COUNT(DISTINCT p.order_id) >= 100
ORDER BY total_payment_value DESC;


-- ---------------------------------------------------------------------
-- Query 6: Running Cumulative Revenue by Month
-- Demonstrates: Cumulative SUM() window function
-- ---------------------------------------------------------------------
WITH order_payments AS (
    SELECT order_id, SUM(payment_value) AS order_revenue
    FROM payments
    GROUP BY order_id
),
monthly_sales AS (
    SELECT
        o.order_month,
        ROUND(SUM(op.order_revenue), 2) AS monthly_revenue
    FROM orders o
    INNER JOIN order_payments op
        ON o.order_id = op.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY o.order_month
)
SELECT
    order_month,
    monthly_revenue,
    SUM(monthly_revenue) OVER (
        ORDER BY order_month
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_revenue
FROM monthly_sales
ORDER BY order_month;
