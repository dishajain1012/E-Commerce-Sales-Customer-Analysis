# E-Commerce Sales & Customer Analytics

An end-to-end, portfolio-ready **Data Analyst** project built with **Python (Pandas, NumPy, Matplotlib, Seaborn)**, **PostgreSQL**, **SQL**, **Jupyter Notebook**, and **Power BI**, using the real-world **Brazilian E-Commerce Public Dataset by Olist**.

Designed specifically to be **clear, practical, well-documented, and easy to explain** during entry-level Data Analyst technical interviews.

---

## 1. Business Problem

An online marketplace generates thousands of orders across multiple sellers, product categories, payment methods, and regions. Management needs reliable answers to key commercial and operational questions:

1. Which months generate the highest revenue?
2. Which product categories perform best?
3. What percentage of customers make repeat purchases?
4. Which customer segments contribute most to revenue?
5. What is the average delivery time?
6. What percentage of delivered orders arrive late?
7. Is there an association between delivery delays and lower review scores?
8. Which sellers perform best based on order value and delivery performance?

---

## 2. Dataset Source

**Brazilian E-Commerce Public Dataset by Olist** (Kaggle):  
https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

### How to Download
1. Open the Kaggle link above (requires a free Kaggle account).
2. Click **Download** and extract the ZIP archive.
3. Place all 9 CSV files inside `data/raw/`:
   - `olist_orders_dataset.csv`
   - `olist_customers_dataset.csv`
   - `olist_order_items_dataset.csv`
   - `olist_products_dataset.csv`
   - `olist_order_payments_dataset.csv`
   - `olist_order_reviews_dataset.csv`
   - `olist_sellers_dataset.csv`
   - `olist_geolocation_dataset.csv`
   - `product_category_name_translation.csv`

> **Note:** Raw and processed CSV files are excluded from Git via `.gitignore`.

---

## 3. Technology Stack

| Layer | Tools Used |
|---|---|
| Data Cleaning & EDA | Python 3, Pandas, NumPy |
| Visualization | Matplotlib, Seaborn |
| Database & Querying | PostgreSQL, SQL, SQLAlchemy, psycopg2 |
| Interactive Exploration | Jupyter Notebook |
| BI Dashboard | Power BI Desktop (DAX & Star Schema) |

---

## 4. Project Architecture

```text
Ecommerce-Analytics/
│
├── data/
│   ├── raw/                        # Place downloaded Kaggle CSVs here
│   └── processed/                  # Cleaned tables + RFM, Cohort & Monthly CSVs
│
├── notebooks/
│   ├── 01_data_exploration.ipynb   # Shapes, types, nulls, duplicates, relationships
│   ├── 02_data_cleaning.ipynb      # Cleaning pipeline & referential integrity checks
│   ├── 03_sales_analysis.ipynb     # Revenue, categories, delivery, reviews, sellers
│   └── 04_customer_analysis.ipynb  # Repeat rate, RFM segmentation, cohort heatmap
│
├── src/
│   ├── data_loader.py              # Load raw/clean CSVs & inspect data quality
│   ├── data_cleaning.py            # Modular table-by-table cleaning pipeline
│   ├── database.py                 # PostgreSQL connection, schema & CSV loader
│   └── analysis.py                 # Core metrics, RFM, cohorts & chart exports
│
├── sql/
│   ├── 01_create_tables.sql        # Normalized schema with PKs, FKs & indexes
│   ├── 02_sales_analysis.sql       # KPIs, monthly revenue, MoM growth (LAG), RANK
│   ├── 03_customer_analysis.sql    # Repeat rate, top spenders, SQL cohort retention
│   ├── 04_delivery_analysis.sql    # Delivery KPIs, state delays, review impact
│   └── 05_product_seller_analysis.sql # Categories, ratings, seller ranking, freight
│
├── dashboard/
│   └── powerbi_dashboard_guide.md  # Full 5-page Power BI & DAX build guide
│
├── reports/
│   ├── business_insights.md        # Template populated once dataset is run
│   └── interview_preparation.md    # 2-min pitch, 25 Q&As, follow-ups & challenges
│
├── screenshots/                    # Generated PNG charts & dashboard previews
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## 5. Installation Instructions

```bash
# 1. Navigate to the project folder
cd Ecommerce-Analytics

# 2. (Optional) Create and activate a virtual environment
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1

# 3. Install required Python packages
pip install -r requirements.txt
```

---

## 6. PostgreSQL Setup

1. Install **PostgreSQL** locally (if not already installed) and open **pgAdmin** or `psql`.
2. Create a database named `ecommerce_analytics`:
   ```sql
   CREATE DATABASE ecommerce_analytics;
   ```
3. Copy `.env.example` to `.env` and fill in your PostgreSQL password:
   ```bash
   # Windows PowerShell:
   Copy-Item .env.example .env
   ```
   Edit `.env`:
   ```env
   DB_HOST=localhost
   DB_PORT=5432
   DB_NAME=ecommerce_analytics
   DB_USER=postgres
   DB_PASSWORD=your_actual_password
   ```

---

## 7. How to Run the Project

### Step 1: Verify raw CSV files
```bash
python src/data_loader.py
```

### Step 2: Clean data & export to `data/processed/`
```bash
python src/data_cleaning.py
```

### Step 3: Run Python analytics, export RFM/Cohort CSVs & generate charts
```bash
python src/analysis.py
```
Charts are saved to `screenshots/`, and analytical tables (`monthly_sales_summary.csv`, `rfm_segments.csv`, `cohort_retention.csv`) are saved to `data/processed/`.

### Step 4: Load data into PostgreSQL & verify row counts
```bash
python src/database.py --step all
```
*(You can also run steps individually: `--step test`, `--step setup`, `--step load`, `--step analytics`, `--step verify`.)*

### Step 5: Launch Jupyter Notebooks
```bash
jupyter notebook
```
Open and run notebooks `01` through `04` inside `notebooks/`.

---

## 8. SQL Analysis Highlights

All SQL scripts inside `sql/` are commented and carefully avoid duplicate counting when joining tables of different granularities (for example, pre-aggregating `payments` and `reviews` to `order_id` before joining to `orders`).

| Script | Key SQL Concepts Demonstrated |
|---|---|
| `01_create_tables.sql` | Normalized DDL, `PRIMARY KEY`, `FOREIGN KEY`, `CHECK`, indexes |
| `02_sales_analysis.sql` | CTEs, `INNER JOIN`, `LAG()`, `RANK()`, cumulative `SUM() OVER()`, subqueries |
| `03_customer_analysis.sql` | `customer_unique_id` repeat rate, `DENSE_RANK()`, `HAVING`, scalar subquery, SQL cohort retention |
| `04_delivery_analysis.sql` | `LEFT JOIN`, `CASE` bucketing, state delivery rankings, delay vs. review score |
| `05_product_seller_analysis.sql` | Multi-table joins, `BOOL_OR()`, `HAVING >= 50` seller threshold, freight-to-price % |

---

## 9. Power BI Dashboard

No `.pbix` file is pre-generated; follow the complete step-by-step instructions in [dashboard/powerbi_dashboard_guide.md](dashboard/powerbi_dashboard_guide.md) to build the 5-page dashboard in Power BI Desktop:

1. **Executive Overview** — Revenue, orders, AOV, unique customers, monthly trend
2. **Customer Analytics** — RFM segments, repeat rate, spending, cohort heatmap
3. **Delivery Analytics** — Avg delivery time, late %, state breakdown, review impact
4. **Product & Seller Analytics** — Top categories, seller rankings, freight cost
5. **Customer Satisfaction** — Rating distribution, category ratings, satisfaction trend

---

## 10. Documentation & Interview Prep

- **Business Findings Template:** [reports/business_insights.md](reports/business_insights.md) *(update with real outputs after running `src/analysis.py`)*
- **Interview Prep Guide:** [reports/interview_preparation.md](reports/interview_preparation.md) *(2-minute pitch, 25 Q&As, 10 follow-ups, challenges & solutions)*

---

## 11. Limitations & Future Improvements

### Current Limitations
- Dataset is historical (Olist orders from 2016–2018) and does not include product cost/profit margin or marketing acquisition spend.
- Correlation between delivery delays and review scores does not alone prove causation.
- Product category translations rely on the provided lookup table; a small number of unmapped entries are labeled `'unknown'`.
- Repeat purchase rate in public e-commerce marketplace snapshots is naturally low because many shoppers buy once during the observed window.

### Future Improvements
- Add **interstate vs. intrastate shipping** analysis (comparing `seller_state` vs. `customer_state`).
- Automate daily ingestion and validation with a scheduled pipeline.
- Build a **category-level seasonality** view in Power BI.
- Publish dashboard screenshots to `screenshots/` and embed them directly in this README.
