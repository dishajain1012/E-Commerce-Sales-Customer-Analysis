-- =====================================================================
-- 04_delivery_analysis.sql
-- Purpose : Average delivery time, late delivery rate, state-level
--           logistics performance, and delivery delay impact on reviews.
-- Key Rule: Average 'reviews' by order_id BEFORE joining to 'orders'
--           so an order with multiple reviews is not counted twice.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Query 1: Overall Delivery Performance KPIs
-- Demonstrates: Conditional aggregation with CASE
-- ---------------------------------------------------------------------
SELECT
    COUNT(*) AS total_delivered_orders,
    ROUND(AVG(delivery_days), 2) AS avg_delivery_days,
    ROUND(AVG(estimated_delivery_days), 2) AS avg_estimated_days,
    ROUND(AVG(delay_days), 2) AS avg_delay_vs_estimate_days,
    SUM(CASE WHEN is_late = TRUE THEN 1 ELSE 0 END) AS late_orders,
    ROUND(
        SUM(CASE WHEN is_late = TRUE THEN 1 ELSE 0 END) * 100.0 / COUNT(*),
        2
    ) AS late_delivery_pct
FROM orders
WHERE order_status = 'delivered'
  AND delivery_days IS NOT NULL
  AND is_late IS NOT NULL;


-- ---------------------------------------------------------------------
-- Query 2: Delivery Performance by Customer State
-- Demonstrates: INNER JOIN, GROUP BY, HAVING, window ranking
-- ---------------------------------------------------------------------
SELECT
    c.customer_state,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(o.delivery_days), 2) AS avg_delivery_days,
    ROUND(
        SUM(CASE WHEN o.is_late = TRUE THEN 1 ELSE 0 END) * 100.0 / COUNT(*),
        2
    ) AS late_delivery_pct,
    RANK() OVER (ORDER BY AVG(o.delivery_days) DESC) AS slowest_state_rank
FROM orders o
INNER JOIN customers c
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'delivered'
  AND o.delivery_days IS NOT NULL
  AND o.is_late IS NOT NULL
GROUP BY c.customer_state
HAVING COUNT(*) >= 300
ORDER BY avg_delivery_days DESC;


-- ---------------------------------------------------------------------
-- Query 3: On-Time vs. Late Delivery — Impact on Review Scores
-- Demonstrates: LEFT JOIN, CTE to prevent review fan-out
-- ---------------------------------------------------------------------
WITH order_reviews AS (
    SELECT
        order_id,
        AVG(review_score) AS avg_order_review
    FROM reviews
    GROUP BY order_id
)
SELECT
    CASE
        WHEN o.is_late = TRUE THEN 'Late Delivery'
        ELSE 'On-Time Delivery'
    END AS delivery_status,
    COUNT(*) AS delivered_orders,
    COUNT(r.avg_order_review) AS reviewed_orders,
    ROUND(AVG(o.delivery_days), 2) AS avg_delivery_days,
    ROUND(AVG(r.avg_order_review), 2) AS avg_review_score
FROM orders o
LEFT JOIN order_reviews r
    ON o.order_id = r.order_id
WHERE o.order_status = 'delivered'
  AND o.is_late IS NOT NULL
GROUP BY delivery_status
ORDER BY avg_review_score DESC;


-- ---------------------------------------------------------------------
-- Query 4: Review Scores by Delay Severity Bucket
-- Demonstrates: CTE, CASE bucketing
-- ---------------------------------------------------------------------
WITH order_reviews AS (
    SELECT order_id, AVG(review_score) AS avg_order_review
    FROM reviews
    GROUP BY order_id
),
delay_buckets AS (
    SELECT
        o.order_id,
        CASE
            WHEN o.delay_days <= -7 THEN '1. Very Early (7+ days early)'
            WHEN o.delay_days <= 0  THEN '2. Early / On Time (0-7 days early)'
            WHEN o.delay_days <= 3  THEN '3. Slightly Late (1-3 days late)'
            WHEN o.delay_days <= 7  THEN '4. Moderately Late (4-7 days late)'
            ELSE                         '5. Very Late (8+ days late)'
        END AS delay_category,
        r.avg_order_review
    FROM orders o
    INNER JOIN order_reviews r
        ON o.order_id = r.order_id
    WHERE o.order_status = 'delivered'
      AND o.delay_days IS NOT NULL
)
SELECT
    delay_category,
    COUNT(*) AS reviewed_orders,
    ROUND(AVG(avg_order_review), 2) AS avg_review_score
FROM delay_buckets
GROUP BY delay_category
ORDER BY delay_category;


-- ---------------------------------------------------------------------
-- Query 5: Monthly Trend of Late Delivery Percentage
-- Demonstrates: GROUP BY, conditional average, LAG()
-- ---------------------------------------------------------------------
WITH monthly_delivery AS (
    SELECT
        order_month,
        COUNT(*) AS delivered_orders,
        ROUND(AVG(delivery_days), 2) AS avg_delivery_days,
        ROUND(
            SUM(CASE WHEN is_late = TRUE THEN 1 ELSE 0 END) * 100.0 / COUNT(*),
            2
        ) AS late_delivery_pct
    FROM orders
    WHERE order_status = 'delivered'
      AND delivery_days IS NOT NULL
      AND is_late IS NOT NULL
    GROUP BY order_month
)
SELECT
    order_month,
    delivered_orders,
    avg_delivery_days,
    late_delivery_pct,
    LAG(late_delivery_pct) OVER (ORDER BY order_month) AS prev_month_late_pct
FROM monthly_delivery
ORDER BY order_month;
