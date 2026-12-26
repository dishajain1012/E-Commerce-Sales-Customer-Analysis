# Power BI Dashboard Implementation Guide

> **Status Note:** A `.pbix` Power BI file has **not** been created automatically because Power BI Desktop `.pbix` files are proprietary binary files built interactively on Windows. Follow this step-by-step guide to connect your data, create the model, add DAX measures, build the 5 pages, and save your dashboard as `dashboard/Ecommerce_Analytics_Dashboard.pbix`.

---

## 1. Prerequisites

1. Download and install **Power BI Desktop** (free from the Microsoft Store or Microsoft website).
2. Complete the Python data cleaning pipeline (`python src/data_cleaning.py`) and analytics export (`python src/analysis.py`).
3. *(Recommended)* Load the cleaned tables and analytical tables into PostgreSQL (`python src/database.py --step all`).
   - **Alternative:** If PostgreSQL is not installed yet, you can load the cleaned CSV files directly from `data/processed/`.

---

## 2. Connecting Power BI to Your Data

### Option A: Connect to PostgreSQL (Recommended)
1. Open **Power BI Desktop** → **Get Data** → **More...** → **Database** → **PostgreSQL database** → **Connect**.
2. Enter:
   - **Server:** `localhost` (or `localhost:5432`)
   - **Database:** `ecommerce_analytics`
   - **Data Connectivity mode:** `Import` (fastest for a ~100k-row dataset)
3. Select **Database** credentials and enter your PostgreSQL username (`postgres`) and password.
4. Check and load these tables:
   - Core tables: `orders`, `customers`, `order_items`, `products`, `payments`, `reviews`, `sellers`
   - Analytical tables: `rfm_segments`, `cohort_retention`, `monthly_sales_summary`
5. Click **Load** (or **Transform Data** to double-check date types and column names).

> **Troubleshooting Tip:** If Power BI shows a driver error for PostgreSQL, install the **Npgsql** driver or use **Option B (CSV)** while setting up PostgreSQL.

### Option B: Connect Directly to Processed CSVs
1. Click **Get Data** → **Text/CSV**.
2. Load each file from `Ecommerce-Analytics/data/processed/`:
   - `orders_clean.csv` (rename query to `orders`)
   - `customers_clean.csv` (`customers`)
   - `order_items_clean.csv` (`order_items`)
   - `products_clean.csv` (`products`)
   - `payments_clean.csv` (`payments`)
   - `reviews_clean.csv` (`reviews`)
   - `sellers_clean.csv` (`sellers`)
   - `rfm_segments.csv` (`rfm_segments`)
   - `cohort_retention.csv` (`cohort_retention`)
   - `monthly_sales_summary.csv` (`monthly_sales_summary`)

---

## 3. Data Model & Table Relationships

Go to **Model View** and create a clean star-schema style model.

### Create a Date Table (Recommended)
Click **Modeling** → **New Table** and paste:
```dax
DimDate =
ADDCOLUMNS (
    CALENDAR ( MIN ( orders[order_purchase_timestamp] ), MAX ( orders[order_purchase_timestamp] ) ),
    "Year", YEAR ( [Date] ),
    "Month Number", MONTH ( [Date] ),
    "Month Name", FORMAT ( [Date], "MMM" ),
    "Year-Month", FORMAT ( [Date], "YYYY-MM" ),
    "Quarter", "Q" & FORMAT ( [Date], "Q" )
)
```
Then create a relationship from `DimDate[Date]` → `orders[order_purchase_timestamp]` (using a Date-only column `order_purchase_date` if needed). Sort `Month Name` by `Month Number`.

### Core Relationships (Single Direction Filtering Preferred)

| From Table (Many `*`) | From Column | To Table (One `1`) | To Column | Cardinality |
|---|---|---|---|---|
| `orders` | `customer_id` | `customers` | `customer_id` | Many-to-One |
| `order_items` | `order_id` | `orders` | `order_id` | Many-to-One |
| `order_items` | `product_id` | `products` | `product_id` | Many-to-One |
| `order_items` | `seller_id` | `sellers` | `seller_id` | Many-to-One |
| `payments` | `order_id` | `orders` | `order_id` | Many-to-One |
| `reviews` | `order_id` | `orders` | `order_id` | Many-to-One |
| `orders` | `order_purchase_date` | `DimDate` | `Date` | Many-to-One |

> **Important Modeling Note:** Keep `rfm_segments` and `cohort_retention` as standalone summary tables (or link `rfm_segments[customer_unique_id]` carefully only if you understand bi-directional filtering). Keeping them standalone prevents accidental filter ambiguity on Executive Overview visuals.

---

## 4. Recommended DAX Measures

Create a blank table called `_Measures` (**Enter Data** → name it `_Measures` → **Load**) to organize all KPIs in one place.

### Sales & Executive KPIs
```dax
Total Revenue =
CALCULATE (
    SUM ( payments[payment_value] ),
    orders[order_status] = "delivered"
)

Total Orders =
CALCULATE (
    DISTINCTCOUNT ( orders[order_id] ),
    orders[order_status] = "delivered"
)

Unique Customers =
CALCULATE (
    DISTINCTCOUNT ( customers[customer_unique_id] ),
    orders[order_status] = "delivered"
)

Average Order Value =
DIVIDE ( [Total Revenue], [Total Orders], 0 )

MoM Revenue Growth % =
VAR CurrentRev = [Total Revenue]
VAR PrevRev =
    CALCULATE (
        [Total Revenue],
        DATEADD ( DimDate[Date], -1, MONTH )
    )
RETURN
    DIVIDE ( CurrentRev - PrevRev, PrevRev, BLANK () )
```

### Customer KPIs
```dax
Repeat Customers =
CALCULATE (
    COUNTROWS ( rfm_segments ),
    rfm_segments[frequency] > 1
)

Repeat Purchase Rate % =
DIVIDE ( [Repeat Customers], COUNTROWS ( rfm_segments ), 0 )

Average Customer Spend =
AVERAGE ( rfm_segments[monetary] )
```

### Delivery KPIs
```dax
Avg Delivery Days =
CALCULATE (
    AVERAGE ( orders[delivery_days] ),
    orders[order_status] = "delivered"
)

Late Orders =
CALCULATE (
    DISTINCTCOUNT ( orders[order_id] ),
    orders[order_status] = "delivered",
    orders[is_late] = TRUE ()
)

Late Delivery % =
DIVIDE ( [Late Orders], [Total Orders], 0 )

On-Time Delivery % =
1 - [Late Delivery %]
```

### Product, Seller & Satisfaction KPIs
```dax
Total Item Sales =
CALCULATE (
    SUM ( order_items[price] ),
    orders[order_status] = "delivered"
)

Average Freight Cost =
CALCULATE (
    AVERAGE ( order_items[freight_value] ),
    orders[order_status] = "delivered"
)

Average Review Score =
CALCULATE (
    AVERAGE ( reviews[review_score] ),
    orders[order_status] = "delivered"
)

Total Reviews =
COUNTROWS ( reviews )
```

---

## 5. Five Dashboard Pages Layout

Use a clean 16:9 canvas (`1280 × 720`), consistent header banner, and cohesive color palette (e.g., Navy `#1B365D`, Teal `#008080`, Coral `#E06D53` for late/warning metrics, Light Gray `#F5F7FA` background).

### Page 1: Executive Overview
- **Purpose:** Instant snapshot of overall business health.
- **KPI Cards (Top Row):**
  - `Total Revenue`
  - `Total Orders`
  - `Average Order Value`
  - `Unique Customers`
- **Charts:**
  - *Line & Clustered Column Chart:* Monthly Revenue (line) & Total Orders (bars) by `DimDate[Year-Month]`.
  - *Donut Chart:* Payment Value by `payments[payment_type]`.
  - *Clustered Bar Chart:* Top 5 States by `Total Revenue`.
- **Slicers:** `DimDate[Year]`, `customers[customer_state]`, `orders[order_status]` (default: `delivered`).

### Page 2: Customer Analytics
- **Purpose:** Customer loyalty, value segmentation, and retention over time.
- **KPI Cards:**
  - `Unique Customers`
  - `Repeat Customers`
  - `Repeat Purchase Rate %`
  - `Average Customer Spend`
- **Charts:**
  - *Clustered Bar Chart:* Customer Count by `rfm_segments[segment]`.
  - *Clustered Bar Chart:* Total Spend (`SUM(rfm_segments[monetary])`) by `rfm_segments[segment]`.
  - *Matrix Visual (Heatmap):* Cohort Retention — Rows: `cohort_retention[cohort_month]`, Columns: `cohort_retention[cohort_index]`, Values: `AVERAGE(cohort_retention[retention_rate_pct])`. Apply **Conditional Formatting → Background color** (white to dark teal).
- **Slicers:** `rfm_segments[segment]`, `rfm_segments[customer_state]`.

### Page 3: Delivery Analytics
- **Purpose:** Measure logistics reliability and its link to customer satisfaction.
- **KPI Cards:**
  - `Avg Delivery Days`
  - `Late Delivery %`
  - `On-Time Delivery %`
  - `Late Orders`
- **Charts:**
  - *Clustered Bar Chart:* `Avg Delivery Days` and `Late Delivery %` by `customers[customer_state]` (sorted slowest first).
  - *Clustered Column Chart:* `Average Review Score` by `orders[is_late]` (renamed On Time / Late via a calculated column).
  - *Line Chart:* Monthly `Late Delivery %` trend by `DimDate[Year-Month]`.
- **Slicers:** `DimDate[Year]`, `customers[customer_state]`.

### Page 4: Product & Seller Analytics
- **Purpose:** Identify best-selling categories, shipping costs, and top-performing sellers.
- **KPI Cards:**
  - `Total Item Sales`
  - `Average Freight Cost`
  - `DISTINCTCOUNT(products[product_id])` (Active Products)
  - `DISTINCTCOUNT(sellers[seller_id])` (Active Sellers)
- **Charts:**
  - *Horizontal Bar Chart:* Top 10 `products[product_category_name_english]` by `Total Item Sales`.
  - *Table / Matrix Visual:* Seller Rankings — `seller_id`, `seller_state`, `Total Orders`, `Total Item Sales`, `Avg Delivery Days`, `On-Time Delivery %` (visual-level filter: `Total Orders >= 50`).
  - *Clustered Bar Chart:* `Average Freight Cost` by top product categories or customer states.
- **Slicers:** `products[product_category_name_english]`, `sellers[seller_state]`, `DimDate[Year]`.

### Page 5: Customer Satisfaction
- **Purpose:** Track customer sentiment across ratings, categories, and time.
- **KPI Cards:**
  - `Average Review Score`
  - `Total Reviews`
  - `% 5-Star Reviews`
  - `% 1-Star Reviews`
- **Charts:**
  - *Clustered Column Chart:* Review Count by `reviews[review_score]` (1 to 5).
  - *Horizontal Bar Chart:* `Average Review Score` by `products[product_category_name_english]` (filter: reviewed orders >= 100).
  - *Line Chart:* Monthly `Average Review Score` trend by `DimDate[Year-Month]`.
- **Slicers:** `DimDate[Year]`, `products[product_category_name_english]`, `orders[is_late]`.

---

## 6. Saving & Sharing Your Portfolio Dashboard

1. Rename every page tab cleanly (`Overview`, `Customers`, `Delivery`, `Products & Sellers`, `Satisfaction`).
2. Save the file as:
   ```
   Ecommerce-Analytics/dashboard/Ecommerce_Analytics_Dashboard.pbix
   ```
3. Take high-resolution screenshots of all 5 pages and save them inside `screenshots/` so recruiters can preview your dashboard directly on GitHub!
