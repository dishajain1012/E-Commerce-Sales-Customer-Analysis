# Interview Preparation Guide — E-Commerce Sales & Customer Analytics

This guide helps you explain every single part of the project clearly, honestly, and confidently in an entry-level Data Analyst technical interview.

---

## 1. Simple 2-Minute Project Explanation (Elevator Pitch)

> *"For my final-year Data Analytics portfolio project, I built an end-to-end **E-Commerce Sales & Customer Analytics** project using the public **Brazilian E-Commerce dataset by Olist**, which spans multiple relational CSV tables including orders, customers, order items, products, payments, reviews, sellers, and geolocation.*
>
> *First, I used **Python and Pandas** to explore data quality issues, clean invalid values, standardize dates and text, translate Portuguese product categories into English, and aggregate the geolocation table so joins wouldn't explode row counts. Next, I designed a normalized **PostgreSQL** schema (`ecommerce_analytics`), loaded the cleaned tables using **SQLAlchemy**, and wrote analytical SQL queries using CTEs, JOINs, `GROUP BY`/`HAVING`, subqueries, and window functions like `RANK()`, `DENSE_RANK()`, and `LAG()`—being very careful to pre-aggregate tables like payments and reviews to avoid double counting.*
>
> *On the customer side, I implemented rule-based **RFM segmentation** (Champions, Loyal Customers, Potential Loyalists, At Risk, and Hibernating) and **monthly cohort retention** using `customer_unique_id`—not `customer_id`, because in Olist `customer_id` changes on every order. Finally, I prepared analytical tables and a **5-page Power BI dashboard** covering Executive Overview, Customer Analytics, Delivery Analytics, Product & Seller Analytics, and Customer Satisfaction so stakeholders can explore KPIs interactively.*
>
> *The goal was to answer practical business questions—like peak revenue months, top categories, repeat purchase rate, delivery delay impact on review scores, and top reliable sellers—with clean, explainable code."*

*(Tip: Once you run the dataset locally, add 2–3 real numbers from `reports/business_insights.md` into your pitch!)*

---

## 2. Project Architecture Explanation

```
Raw CSVs (Kaggle Olist)
        │
        ▼
Python (Pandas / NumPy) ──► data_loader.py & data_cleaning.py
        │                     • Validate keys, dates, nulls, duplicates
        │                     • Fix typos, translate categories, aggregate geolocation
        ▼
Cleaned CSVs (data/processed/)
        │
        ├──► PostgreSQL (ecommerce_analytics) ──► 5 SQL scripts (sales, customers, delivery, sellers)
        │
        ├──► Python EDA & Segmentation (analysis.py + 4 Jupyter Notebooks)
        │       • RFM segments, cohort retention, charts in screenshots/
        │
        └──► Power BI Desktop (5-Page Interactive Dashboard)
```

---

## 3. Dataset Explanation

The **Brazilian E-Commerce Public Dataset by Olist** has 9 CSV files:
- `olist_orders_dataset.csv`: Core table (`order_id`, `customer_id`, status, 5 lifecycle timestamps).
- `olist_customers_dataset.csv`: Customer location and IDs (`customer_id` per order, `customer_unique_id` per real person).
- `olist_order_items_dataset.csv`: Line-item details (`price`, `freight_value`, `product_id`, `seller_id`).
- `olist_products_dataset.csv`: Product dimensions and Portuguese category names.
- `product_category_name_translation.csv`: Lookup table mapping Portuguese categories to English.
- `olist_order_payments_dataset.csv`: Payment type, installments, and value (can have multiple rows per order).
- `olist_order_reviews_dataset.csv`: 1–5 star ratings and customer comments.
- `olist_sellers_dataset.csv`: Seller IDs and locations.
- `olist_geolocation_dataset.csv`: Zip code prefixes with latitude/longitude coordinates (many duplicate rows per zip in raw form).

---

## 4. Why Each Tool Was Chosen

### Why Python?
- Ideal for repeatable data cleaning, missing-value handling, date parsing, RFM scoring, cohort pivot tables, and Matplotlib/Seaborn exploratory charts.
- Separating reusable functions into `src/` keeps the notebooks clean and avoids copying code everywhere.

### Why PostgreSQL?
- Real companies store transactional data in relational databases, not loose CSV files.
- Enforces **data integrity** via primary keys, foreign keys, `CHECK` constraints, and indexes.
- Lets us demonstrate production-style SQL skills (`CTE`, `JOIN`, `GROUP BY`, `HAVING`, subqueries, `LAG`, `RANK`, `DENSE_RANK`).

### Why Power BI?
- Non-technical stakeholders prefer interactive dashboards over Jupyter Notebooks.
- Lets users slice revenue, late deliveries, and review scores by year, state, category, and segment using pre-built DAX measures.

---

## 5. Explanation of Every Major Analysis

1. **Data Exploration & Cleaning:** Checked row counts, nulls, duplicates, and relationships. Fixed impossible delivery dates (`delivered < purchase`), translated categories, filled missing dimensions with median, and collapsed geolocation to 1 row per zip prefix.
2. **Monthly Sales & AOV:** Aggregated `payments` by `order_id` first, joined to `delivered` orders, and computed revenue, orders, AOV, cumulative revenue, and MoM growth (`LAG()`).
3. **Repeat Purchase Rate:** Counted delivered orders per `customer_unique_id` to see what % placed 2+ orders.
4. **RFM Segmentation:** Measured Recency (days since last order), Frequency (delivered order count), and Monetary (total spend), scored each metric, and mapped customers into 5 clear segments using business rules (no black-box ML!).
5. **Cohort Retention:** Grouped customers by their first purchase month (`cohort_month`) and tracked the % still buying in Months `0, 1, 2, ...` to visualize retention decay in a heatmap.
6. **Delivery Delays vs. Reviews:** Calculated `delivery_days` and `delay_days = delivered - estimated`, flagged `is_late`, compared average review scores on-time vs. late, and checked delay severity buckets.
7. **Seller Performance:** Aggregated item sales and delivery status per `(seller_id, order_id)` first, then filtered to sellers with `>= 50` delivered orders so small 1-order sellers do not distort rankings.

---

## 6. 25 Likely Technical Interview Questions & Answers

1. **What is the difference between `customer_id` and `customer_unique_id` in this dataset?**
   `customer_id` is generated fresh for every single order, so one person ordering twice has two `customer_id`s. `customer_unique_id` identifies the actual person across orders—so repeat purchase rate, RFM, and cohorts *must* use `customer_unique_id`.

2. **Why did you aggregate `payments` before joining to `orders`?**
   An order can have multiple payment rows (for example, a voucher plus a credit card). Joining directly to `order_items` or `orders` multiplies rows and inflates revenue/order counts (a fan-out bug). Aggregating to `order_id` first guarantees one row per order.

3. **How do you handle `geolocation` having over a million rows with duplicate zip codes?**
   I filtered out extreme coordinates outside Brazil and grouped by `geolocation_zip_code_prefix`, taking the mean latitude/longitude and first city/state. That gives a clean 1-row-per-zip lookup table.

4. **Why did you fill missing product dimensions with the median instead of the mean?**
   Product weights and dimensions are right-skewed with heavy outliers. The median is much less affected by extreme values than the mean.

5. **Why did you filter to `order_status = 'delivered'` for revenue and delivery KPIs?**
   Canceled, unavailable, or unfinished orders should not be counted as completed sales, and they do not have valid delivery timestamps.

6. **What is the difference between `INNER JOIN` and `LEFT JOIN`?**
   `INNER JOIN` returns only matching rows in both tables. `LEFT JOIN` keeps every row from the left table and fills unmatched right-side columns with `NULL`. I used `LEFT JOIN` when joining orders to reviews so delivered orders without a review aren't dropped from the order count.

7. **What is the difference between `WHERE` and `HAVING`?**
   `WHERE` filters individual rows *before* grouping. `HAVING` filters aggregated groups *after* `GROUP BY` (for example, keeping only sellers with `HAVING COUNT(*) >= 50`).

8. **What is a CTE (Common Table Expression)? Why use it over subqueries?**
   A CTE (`WITH name AS (...)`) defines a temporary named result set inside a query. It makes multi-step logic—like aggregating payments, then computing monthly revenue, then calculating MoM growth—much easier to read and debug than deeply nested subqueries.

9. **What is the difference between `RANK()` and `DENSE_RANK()`?**
   Both assign ranks with ties getting the same rank. `RANK()` skips the next number after a tie (`1, 1, 3`), while `DENSE_RANK()` does not (`1, 1, 2`).

10. **How does `LAG()` help in sales analysis?**
    `LAG(monthly_revenue) OVER (ORDER BY order_month)` fetches the previous month's revenue on the current row so we can easily compute month-over-month (MoM) revenue growth %.

11. **Why use `NULLIF(..., 0)` in division?**
    To prevent division-by-zero errors when the denominator (like previous month's revenue) is `0`.

12. **What is a primary key vs. a foreign key?**
    A primary key uniquely identifies each row in a table (no nulls, no duplicates). A foreign key links to a primary key in another table to enforce referential integrity (e.g., `order_items.order_id` references `orders.order_id`).

13. **Why did you use a composite primary key on `order_items`?**
    Because `order_id` repeats when an order has multiple products. Together, `(order_id, order_item_id)` uniquely identifies each line item.

14. **Why did you add indexes in `01_create_tables.sql`?**
    Indexes on frequently filtered or joined columns (like `customer_unique_id`, `order_status`, `order_month`, `seller_id`) speed up analytical queries.

15. **What is RFM analysis?**
    RFM stands for **Recency** (days since last purchase), **Frequency** (number of orders), and **Monetary** (total money spent). It's a simple, business-friendly way to segment customers by value and engagement.

16. **Why did you use rule-based Frequency scoring instead of `pd.qcut()` for Frequency?**
    In Olist, the vast majority of customers only purchase once. Quintile binning (`qcut`) fails or creates duplicate bin edges when most values are `1`, so simple rules (`1 order → 2`, `2 orders → 4`, `3+ orders → 5`) are cleaner and easier to explain.

17. **What is Cohort Retention Analysis?**
    It groups customers by the month of their first purchase (a cohort) and measures what percentage return to buy again in Month 1, Month 2, etc. It reveals whether retention improves or drops off over time.

18. **What does a correlation between delivery delay and review score tell us—and what does it NOT tell us?**
    A negative correlation shows that larger delivery delays are associated with lower review scores. It does *not* by itself prove causation, because other factors (product quality, wrong item shipped, seller communication) can also affect ratings.

19. **Why did you set a minimum threshold of 50 delivered orders when ranking sellers?**
    Without a minimum volume threshold, a seller with 1 order delivered early and priced high could appear at the top with a 100% on-time rate, which isn't statistically reliable.

20. **How did you keep `payment_value` and `order_items.price` straight?**
    `order_items.price` is the item price (excluding shipping/freight), whereas `payments.payment_value` is what the customer actually paid (including freight and any vouchers/installments). Knowing the exact definition avoids confusion when comparing SQL totals.

21. **Why do you parse zip codes as strings (`dtype=str` and `zfill(5)`)?**
    Zip codes are identifiers, not numbers you do math on. Loading them as integers strips leading zeros (e.g., `01310` becomes `1310`).

22. **What is a star schema in Power BI?**
    A central **fact table** (like `orders` or `order_items`) connected via one-to-many relationships to **dimension tables** (`customers`, `products`, `sellers`, `DimDate`). It keeps dashboards fast and filter behavior predictable.

23. **What is the difference between a calculated column and a DAX measure?**
    A calculated column is computed row-by-row during data refresh and stored in the model (uses RAM). A measure (like `Average Order Value = DIVIDE([Total Revenue], [Total Orders], 0)`) is calculated dynamically at query time based on active slicers/filters.

24. **Why use `DIVIDE(a, b, 0)` instead of `a / b` in DAX?**
    `DIVIDE()` safely handles divide-by-zero conditions by returning `0` (or `BLANK()`) instead of crashing the visual with an error.

25. **Why did you use `.env` and `.gitignore`?**
    To keep sensitive database passwords out of source code and GitHub, while `.env.example` shows other developers which variables to configure.

---

## 7. 10 Possible Project Follow-Up Questions

1. *If you had more data, what extra columns would help this analysis most?* (Marketing channel/CAC, product margin/cost, carrier name, customer return reasons.)
2. *How would you automate this pipeline to run every day?* (Scheduled Python script or Apache Airflow / cron job ingesting new incremental rows.)
3. *How do you handle an order with two different items from two different sellers in seller ranking?* (We aggregate to `(seller_id, order_id)` first so seller delivery performance is measured at the order level for each seller.)
4. *How would you measure whether a discount campaign improved repeat purchases?* (Compare Month-1/Month-3 cohort retention before vs. after the campaign for eligible customers.)
5. *If a dashboard page loads slowly in Power BI, how would you optimize it?* (Use Import mode, remove unused columns like long text comments if unneeded, prefer star schema over bi-directional joins, use measures instead of unnecessary calculated columns.)
6. *What happens if an order has multiple reviews?* (We average `review_score` per `order_id` before joining to `orders` so order counts and delivery days aren't duplicated.)
7. *How would you handle `customer_state` vs `seller_state` shipping analysis?* (Compare same-state vs. cross-state orders to test if interstate shipping explains late deliveries.)
8. *What SQL query would you write to find each category's #1 top-selling product?* (A CTE computing product sales per category + `RANK() OVER (PARTITION BY category ORDER BY sales DESC)`, then filtering `WHERE rnk = 1`.)
9. *What business action would you recommend first if late deliveries heavily hurt reviews?* (Adjust overly optimistic estimated delivery dates in slow states, monitor carrier SLAs, and flag chronic late sellers.)
10. *How did you verify that your Python and SQL calculations agree?* (Cross-checked key totals—delivered orders, total revenue, repeat rate, and average delivery days—between `analysis.py` and the corresponding SQL queries.)

---

## 8. Challenges Faced & Solutions

| Challenge | Why It Happened | Solution |
|---|---|---|
| **Double counting revenue & orders** | One order can have multiple items, payments, or reviews. | Pre-aggregated `payments`, `order_items`, and `reviews` to `order_id` inside CTEs / Pandas `groupby` before joining. |
| **Wrong repeat purchase rate** | Olist generates a new `customer_id` for every order. | Used `customer_unique_id` consistently across Python, SQL, RFM, and Cohort analysis. |
| **Geolocation row explosion** | Raw geolocation has 1M+ rows with multiple coordinates per zip code. | Aggregated to 1 row per `geolocation_zip_code_prefix` using mean lat/lng and removed out-of-Brazil coordinates. |
| **RFM `qcut()` bin error on Frequency** | Most customers only order once, creating duplicate bin edges. | Used clean, explainable rule-based scoring for Frequency (`1 -> 2`, `2 -> 4`, `3+ -> 5`). |
| **Typos & Portuguese category names** | Raw `products` file spells `length` as `lenght` and uses Portuguese labels. | Renamed columns cleanly and left-joined the English translation CSV, filling unknowns as `'unknown'`. |
| **Small-sample seller distortion** | Sellers with 1–2 orders could rank #1 on on-time rate. | Added a `>= 50` delivered orders filter (`HAVING COUNT(*) >= 50`) for fair seller comparisons. |
