-- =====================================================================
-- 05_product_seller_analysis.sql
-- Purpose : Top product categories, average freight, category ratings,
--           and seller performance based on sales value & on-time rate.
-- Key Rule: Keep aggregation grain consistent (item level for category
--           sales; order level for seller delivery KPIs).
-- =====================================================================

-- ---------------------------------------------------------------------
-- Query 1: Top 15 Product Categories by Total Sales
-- Demonstrates: Multi-table INNER JOIN, GROUP BY, RANK()
-- ---------------------------------------------------------------------
SELECT
    RANK() OVER (ORDER BY SUM(oi.price) DESC) AS sales_rank,
    p.product_category_name_english AS category,
    COUNT(DISTINCT oi.order_id) AS total_orders,
    COUNT(*) AS units_sold,
    ROUND(SUM(oi.price), 2) AS total_sales,
    ROUND(AVG(oi.price), 2) AS avg_item_price,
    ROUND(AVG(oi.freight_value), 2) AS avg_freight_cost
FROM order_items oi
INNER JOIN orders o
    ON oi.order_id = o.order_id
INNER JOIN products p
    ON oi.product_id = p.product_id
WHERE o.order_status = 'delivered'
GROUP BY p.product_category_name_english
ORDER BY total_sales DESC
LIMIT 15;


-- ---------------------------------------------------------------------
-- Query 2: Best & Worst Rated Categories (Minimum 100 Reviewed Orders)
-- Demonstrates: CTE, LEFT JOIN, HAVING
-- ---------------------------------------------------------------------
WITH order_reviews AS (
    SELECT order_id, AVG(review_score) AS avg_order_review
    FROM reviews
    GROUP BY order_id
),
category_reviews AS (
    SELECT DISTINCT
        oi.order_id,
        p.product_category_name_english AS category,
        r.avg_order_review
    FROM order_items oi
    INNER JOIN orders o
        ON oi.order_id = o.order_id
    INNER JOIN products p
        ON oi.product_id = p.product_id
    LEFT JOIN order_reviews r
        ON o.order_id = r.order_id
    WHERE o.order_status = 'delivered'
      AND r.avg_order_review IS NOT NULL
)
SELECT
    category,
    COUNT(*) AS reviewed_orders,
    ROUND(AVG(avg_order_review), 2) AS avg_review_score,
    DENSE_RANK() OVER (ORDER BY AVG(avg_order_review) DESC) AS rating_rank
FROM category_reviews
GROUP BY category
HAVING COUNT(*) >= 100
ORDER BY avg_review_score DESC
LIMIT 15;


-- ---------------------------------------------------------------------
-- Query 3: Top 15 Sellers by Sales Value & Delivery Performance
-- Notes   : Filters to sellers with >= 50 delivered orders so tiny
--           sellers with 1 lucky order do not distort the rankings.
-- Demonstrates: CTE, INNER JOIN, GROUP BY, HAVING, RANK()
-- ---------------------------------------------------------------------
WITH seller_order_level AS (
    SELECT
        oi.seller_id,
        oi.order_id,
        SUM(oi.price) AS seller_order_sales,
        MAX(o.delivery_days) AS delivery_days,
        BOOL_OR(o.is_late) AS is_late
    FROM order_items oi
    INNER JOIN orders o
        ON oi.order_id = o.order_id
    WHERE o.order_status = 'delivered'
      AND o.delivery_days IS NOT NULL
      AND o.is_late IS NOT NULL
    GROUP BY oi.seller_id, oi.order_id
)
SELECT
    RANK() OVER (ORDER BY SUM(sol.seller_order_sales) DESC) AS revenue_rank,
    sol.seller_id,
    s.seller_state,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(sol.seller_order_sales), 2) AS total_sales,
    ROUND(AVG(sol.seller_order_sales), 2) AS avg_order_sales,
    ROUND(AVG(sol.delivery_days), 2) AS avg_delivery_days,
    ROUND(
        SUM(CASE WHEN sol.is_late = FALSE THEN 1 ELSE 0 END) * 100.0 / COUNT(*),
        2
    ) AS on_time_delivery_pct
FROM seller_order_level sol
INNER JOIN sellers s
    ON sol.seller_id = s.seller_id
GROUP BY sol.seller_id, s.seller_state
HAVING COUNT(*) >= 50
ORDER BY total_sales DESC
LIMIT 15;


-- ---------------------------------------------------------------------
-- Query 4: Sellers with Both High Sales & High On-Time Delivery Rate
-- Demonstrates: CTEs and a scalar subquery comparing to average sales
-- ---------------------------------------------------------------------
WITH seller_order_level AS (
    SELECT
        oi.seller_id,
        oi.order_id,
        SUM(oi.price) AS seller_order_sales,
        BOOL_OR(o.is_late) AS is_late
    FROM order_items oi
    INNER JOIN orders o
        ON oi.order_id = o.order_id
    WHERE o.order_status = 'delivered'
      AND o.is_late IS NOT NULL
    GROUP BY oi.seller_id, oi.order_id
),
seller_stats AS (
    SELECT
        sol.seller_id,
        s.seller_state,
        COUNT(*) AS delivered_orders,
        ROUND(SUM(sol.seller_order_sales), 2) AS total_sales,
        ROUND(
            SUM(CASE WHEN sol.is_late = FALSE THEN 1 ELSE 0 END) * 100.0 / COUNT(*),
            2
        ) AS on_time_pct
    FROM seller_order_level sol
    INNER JOIN sellers s
        ON sol.seller_id = s.seller_id
    GROUP BY sol.seller_id, s.seller_state
    HAVING COUNT(*) >= 50
)
SELECT
    seller_id,
    seller_state,
    delivered_orders,
    total_sales,
    on_time_pct
FROM seller_stats
WHERE on_time_pct >= 95.0
  AND total_sales > (SELECT AVG(total_sales) FROM seller_stats)
ORDER BY total_sales DESC
LIMIT 15;


-- ---------------------------------------------------------------------
-- Query 5: Average Freight Cost by Customer State (Top 10 Highest)
-- Demonstrates: Joining items -> orders -> customers
-- ---------------------------------------------------------------------
SELECT
    c.customer_state,
    COUNT(*) AS items_shipped,
    ROUND(AVG(oi.freight_value), 2) AS avg_freight_cost,
    ROUND(AVG(oi.price), 2) AS avg_item_price,
    ROUND(AVG(oi.freight_value) * 100.0 / NULLIF(AVG(oi.price), 0), 2) AS freight_to_price_pct
FROM order_items oi
INNER JOIN orders o
    ON oi.order_id = o.order_id
INNER JOIN customers c
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'delivered'
GROUP BY c.customer_state
HAVING COUNT(*) >= 500
ORDER BY avg_freight_cost DESC
LIMIT 10;
