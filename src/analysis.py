"""
analysis.py
-----------
Runs core business analytics on the cleaned Olist CSV datasets in
data/processed/, generates interview-ready Matplotlib/Seaborn charts in
screenshots/, and exports analytical tables for Power BI:
  - data/processed/rfm_segments.csv
  - data/processed/cohort_retention.csv
  - data/processed/monthly_sales_summary.csv

All metrics are computed strictly from real data—no fabricated numbers.
"""

from pathlib import Path
from typing import Dict
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from data_loader import PROCESSED_DATA_DIR, SCREENSHOTS_DIR, load_processed_data

# Apply a clean, consistent chart theme across all outputs
sns.set_theme(style="whitegrid", palette="deep")
plt.rcParams["figure.figsize"] = (11, 5.5)
plt.rcParams["axes.titlesize"] = 13
plt.rcParams["axes.titleweight"] = "bold"


def get_delivered_orders(orders: pd.DataFrame) -> pd.DataFrame:
    """Filter orders to completed deliveries for revenue and delivery KPIs."""
    return orders[orders["order_status"] == "delivered"].copy()


def build_monthly_sales_summary(
    orders: pd.DataFrame,
    payments: pd.DataFrame,
    customers: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculate monthly revenue, order volume, unique customers, and AOV.

    Payments are aggregated to order_id FIRST to prevent duplicate rows
    when an order has multiple payment methods (e.g., voucher + credit card).
    """
    delivered = get_delivered_orders(orders)
    order_payments = (
        payments.groupby("order_id", as_index=False)["payment_value"]
        .sum()
        .rename(columns={"payment_value": "order_revenue"})
    )

    merged = (
        delivered[["order_id", "customer_id", "order_month"]]
        .merge(order_payments, on="order_id", how="inner")
        .merge(customers[["customer_id", "customer_unique_id"]], on="customer_id", how="inner")
    )

    monthly = (
        merged.groupby("order_month", as_index=False)
        .agg(
            total_revenue=("order_revenue", "sum"),
            total_orders=("order_id", "nunique"),
            unique_customers=("customer_unique_id", "nunique"),
        )
        .sort_values("order_month")
    )
    monthly["total_revenue"] = monthly["total_revenue"].round(2)
    monthly["avg_order_value"] = (monthly["total_revenue"] / monthly["total_orders"]).round(2)
    monthly["mom_revenue_growth_pct"] = (monthly["total_revenue"].pct_change() * 100).round(2)
    return monthly


def build_category_performance(
    orders: pd.DataFrame,
    order_items: pd.DataFrame,
    products: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate item revenue, orders, units sold, and average freight by English category."""
    delivered_ids = set(get_delivered_orders(orders)["order_id"])
    items = order_items[order_items["order_id"].isin(delivered_ids)].merge(
        products[["product_id", "product_category_name_english"]],
        on="product_id",
        how="left",
    )

    category_summary = (
        items.groupby("product_category_name_english", as_index=False)
        .agg(
            total_sales=("price", "sum"),
            total_freight=("freight_value", "sum"),
            total_revenue_incl_freight=("item_total_value", "sum"),
            total_orders=("order_id", "nunique"),
            units_sold=("order_item_id", "count"),
            avg_price=("price", "mean"),
            avg_freight=("freight_value", "mean"),
        )
        .sort_values("total_sales", ascending=False)
    )
    for col in ["total_sales", "total_freight", "total_revenue_incl_freight", "avg_price", "avg_freight"]:
        category_summary[col] = category_summary[col].round(2)
    return category_summary


def calculate_rfm_segments(
    orders: pd.DataFrame,
    payments: pd.DataFrame,
    customers: pd.DataFrame,
) -> pd.DataFrame:
    """
    Build understandable RFM (Recency, Frequency, Monetary) customer segmentation.

    Uses customer_unique_id (the actual person) instead of customer_id (per order).
    Snapshot date is set to 1 day after the latest delivered order in the dataset.
    """
    delivered = get_delivered_orders(orders)
    order_payments = (
        payments.groupby("order_id", as_index=False)["payment_value"]
        .sum()
        .rename(columns={"payment_value": "order_revenue"})
    )

    customer_orders = (
        delivered[["order_id", "customer_id", "order_purchase_timestamp"]]
        .merge(order_payments, on="order_id", how="inner")
        .merge(
            customers[["customer_id", "customer_unique_id", "customer_state"]],
            on="customer_id",
            how="inner",
        )
    )

    snapshot_date = customer_orders["order_purchase_timestamp"].max() + pd.Timedelta(days=1)

    rfm = customer_orders.groupby("customer_unique_id", as_index=False).agg(
        last_purchase_date=("order_purchase_timestamp", "max"),
        frequency=("order_id", "nunique"),
        monetary=("order_revenue", "sum"),
        customer_state=("customer_state", "first"),
    )
    rfm["recency"] = (snapshot_date - rfm["last_purchase_date"]).dt.days
    rfm["monetary"] = rfm["monetary"].round(2)

    # Recency score: 5 = most recent, 1 = oldest purchase
    rfm["r_score"] = pd.qcut(rfm["recency"], q=5, labels=[5, 4, 3, 2, 1]).astype(int)

    # Frequency score: Because most Olist customers order once, simple rule-based
    # scoring avoids duplicate bin-edge errors and is easy to explain in interviews.
    rfm["f_score"] = np.where(rfm["frequency"] >= 3, 5, np.where(rfm["frequency"] == 2, 4, 2))

    # Monetary score: 5 = highest spend, 1 = lowest spend
    rfm["m_score"] = pd.qcut(rfm["monetary"].rank(method="first"), q=5, labels=[1, 2, 3, 4, 5]).astype(int)

    rfm["rfm_score"] = rfm["r_score"].astype(str) + rfm["f_score"].astype(str) + rfm["m_score"].astype(str)

    def assign_segment(row: pd.Series) -> str:
        """Assign each customer to one of five clear business segments."""
        r, f, m = row["r_score"], row["f_score"], row["m_score"]
        if r >= 4 and f >= 4 and m >= 4:
            return "Champions"
        if r >= 3 and (f >= 4 or m >= 4):
            return "Loyal Customers"
        if r >= 4 and m >= 2:
            return "Potential Loyalists"
        if r <= 2 and (f >= 4 or m >= 3):
            return "At Risk"
        return "Hibernating"

    rfm["segment"] = rfm.apply(assign_segment, axis=1)
    return rfm


def calculate_cohort_retention(
    orders: pd.DataFrame,
    customers: pd.DataFrame,
) -> pd.DataFrame:
    """
    Build a monthly cohort retention table (in tidy long format AND pivot-friendly)
    based on each customer_unique_id's first delivered purchase month.
    """
    delivered = get_delivered_orders(orders)[["order_id", "customer_id", "order_purchase_timestamp"]]
    df = delivered.merge(
        customers[["customer_id", "customer_unique_id"]],
        on="customer_id",
        how="inner",
    )

    df["order_period"] = df["order_purchase_timestamp"].dt.to_period("M")
    df["cohort_period"] = df.groupby("customer_unique_id")["order_period"].transform("min")

    # Months elapsed since the customer's first purchase
    df["cohort_index"] = (
        (df["order_period"].dt.year - df["cohort_period"].dt.year) * 12
        + (df["order_period"].dt.month - df["cohort_period"].dt.month)
    )

    cohort_counts = (
        df.groupby(["cohort_period", "cohort_index"], as_index=False)["customer_unique_id"]
        .nunique()
        .rename(columns={"customer_unique_id": "active_customers"})
    )

    cohort_sizes = (
        cohort_counts[cohort_counts["cohort_index"] == 0][["cohort_period", "active_customers"]]
        .rename(columns={"active_customers": "cohort_size"})
    )

    retention = cohort_counts.merge(cohort_sizes, on="cohort_period", how="left")
    retention["retention_rate_pct"] = (
        (retention["active_customers"] / retention["cohort_size"]) * 100
    ).round(2)
    retention["cohort_month"] = retention["cohort_period"].astype(str)

    return retention[
        ["cohort_month", "cohort_index", "cohort_size", "active_customers", "retention_rate_pct"]
    ].sort_values(["cohort_month", "cohort_index"])


def calculate_delivery_vs_reviews(
    orders: pd.DataFrame,
    reviews: pd.DataFrame,
) -> Dict[str, object]:
    """Compare review scores for on-time vs. late delivered orders."""
    delivered = get_delivered_orders(orders).dropna(subset=["delivery_days", "delay_days"])
    # Take average review score per order so multiple reviews don't duplicate order timing
    order_reviews = reviews.groupby("order_id", as_index=False)["review_score"].mean()
    merged = delivered.merge(order_reviews, on="order_id", how="inner")
    merged["delivery_status"] = np.where(merged["delay_days"] > 0, "Late", "On Time")

    comparison = merged.groupby("delivery_status", as_index=False).agg(
        orders=("order_id", "nunique"),
        avg_delivery_days=("delivery_days", "mean"),
        avg_review_score=("review_score", "mean"),
    )
    comparison["avg_delivery_days"] = comparison["avg_delivery_days"].round(2)
    comparison["avg_review_score"] = comparison["avg_review_score"].round(2)

    correlation = merged["delay_days"].corr(merged["review_score"])
    return {
        "avg_delivery_days": round(float(delivered["delivery_days"].mean()), 2),
        "late_delivery_pct": round(float((delivered["delay_days"] > 0).mean() * 100), 2),
        "correlation_delay_review": round(float(correlation), 4),
        "comparison": comparison,
        "detail_df": merged,
    }


def calculate_top_sellers(
    orders: pd.DataFrame,
    order_items: pd.DataFrame,
    min_orders: int = 50,
) -> pd.DataFrame:
    """Rank sellers by total item sales and on-time delivery percentage."""
    delivered = get_delivered_orders(orders)[["order_id", "delivery_days", "delay_days"]]
    merged = order_items.merge(delivered, on="order_id", how="inner")
    merged["is_on_time"] = (merged["delay_days"] <= 0).astype(float)

    seller_summary = merged.groupby("seller_id", as_index=False).agg(
        total_orders=("order_id", "nunique"),
        total_sales=("price", "sum"),
        avg_delivery_days=("delivery_days", "mean"),
        on_time_rate_pct=("is_on_time", lambda x: x.mean() * 100),
    )
    seller_summary = seller_summary[seller_summary["total_orders"] >= min_orders].copy()
    seller_summary["total_sales"] = seller_summary["total_sales"].round(2)
    seller_summary["avg_delivery_days"] = seller_summary["avg_delivery_days"].round(2)
    seller_summary["on_time_rate_pct"] = seller_summary["on_time_rate_pct"].round(2)
    return seller_summary.sort_values("total_sales", ascending=False)


def save_core_charts(
    monthly: pd.DataFrame,
    categories: pd.DataFrame,
    rfm: pd.DataFrame,
    delivery_info: Dict[str, object],
    reviews: pd.DataFrame,
    output_dir: Path = SCREENSHOTS_DIR,
) -> None:
    """Generate clean, portfolio-ready PNG charts in screenshots/."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Monthly revenue trend
    fig, ax = plt.subplots()
    ax.plot(monthly["order_month"], monthly["total_revenue"] / 1000, marker="o", color="#1f77b4", linewidth=2.2)
    ax.set_title("Monthly Revenue Trend (Delivered Orders)")
    ax.set_xlabel("Order Month")
    ax.set_ylabel("Revenue (R$ Thousands)")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    fig.savefig(output_dir / "01_monthly_revenue_trend.png", dpi=150)
    plt.close(fig)

    # 2. Top 10 product categories by revenue
    top10 = categories.head(10).sort_values("total_sales", ascending=True)
    fig, ax = plt.subplots()
    ax.barh(top10["product_category_name_english"], top10["total_sales"] / 1000, color="#2ca02c")
    ax.set_title("Top 10 Product Categories by Sales")
    ax.set_xlabel("Sales (R$ Thousands)")
    ax.set_ylabel("Product Category")
    plt.tight_layout()
    fig.savefig(output_dir / "02_top_product_categories.png", dpi=150)
    plt.close(fig)

    # 3. RFM customer segments revenue contribution
    seg_rev = (
        rfm.groupby("segment", as_index=False)
        .agg(customers=("customer_unique_id", "count"), revenue=("monetary", "sum"))
        .sort_values("revenue", ascending=False)
    )
    fig, ax = plt.subplots()
    sns.barplot(data=seg_rev, x="segment", y=seg_rev["revenue"] / 1000, hue="segment", legend=False, ax=ax)
    ax.set_title("Total Revenue by RFM Customer Segment")
    ax.set_xlabel("Customer Segment")
    ax.set_ylabel("Total Revenue (R$ Thousands)")
    plt.tight_layout()
    fig.savefig(output_dir / "03_rfm_segment_revenue.png", dpi=150)
    plt.close(fig)

    # 4. Delivery status vs average review score
    comp = delivery_info["comparison"]
    fig, ax = plt.subplots(figsize=(7, 5))
    sns.barplot(data=comp, x="delivery_status", y="avg_review_score", hue="delivery_status", legend=False, ax=ax)
    ax.set_ylim(0, 5)
    ax.set_title("Average Review Score: On-Time vs. Late Deliveries")
    ax.set_xlabel("Delivery Status")
    ax.set_ylabel("Average Review Score (1-5)")
    plt.tight_layout()
    fig.savefig(output_dir / "04_delivery_vs_reviews.png", dpi=150)
    plt.close(fig)

    # 5. Review score distribution
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.countplot(data=reviews, x="review_score", color="#4c72b0", ax=ax)
    ax.set_title("Distribution of Customer Review Scores")
    ax.set_xlabel("Review Score")
    ax.set_ylabel("Number of Reviews")
    plt.tight_layout()
    fig.savefig(output_dir / "05_review_score_distribution.png", dpi=150)
    plt.close(fig)

    print(f"Saved 5 charts to: {output_dir}")


def run_full_analysis(
    processed_dir: Path = PROCESSED_DATA_DIR,
    screenshots_dir: Path = SCREENSHOTS_DIR,
) -> Dict[str, object]:
    """Run all calculations, export Power BI CSV tables, and generate charts."""
    data = load_processed_data(processed_dir)

    monthly = build_monthly_sales_summary(data["orders"], data["payments"], data["customers"])
    categories = build_category_performance(data["orders"], data["order_items"], data["products"])
    rfm = calculate_rfm_segments(data["orders"], data["payments"], data["customers"])
    cohort = calculate_cohort_retention(data["orders"], data["customers"])
    delivery_info = calculate_delivery_vs_reviews(data["orders"], data["reviews"])
    sellers = calculate_top_sellers(data["orders"], data["order_items"])

    # Export analytical tables for Power BI and PostgreSQL
    monthly.to_csv(processed_dir / "monthly_sales_summary.csv", index=False)
    rfm.to_csv(processed_dir / "rfm_segments.csv", index=False)
    cohort.to_csv(processed_dir / "cohort_retention.csv", index=False)
    print(f"Exported analytical tables to: {processed_dir}")

    save_core_charts(monthly, categories, rfm, delivery_info, data["reviews"], screenshots_dir)

    repeat_rate = round(float((rfm["frequency"] > 1).mean() * 100), 2)
    print("\n=== KEY METRICS (FROM ACTUAL DATA) ===")
    print(f"Total delivered revenue: R$ {monthly['total_revenue'].sum():,.2f}")
    print(f"Total delivered orders:  {monthly['total_orders'].sum():,}")
    print(f"Unique customers:        {len(rfm):,}")
    print(f"Repeat purchase rate:    {repeat_rate}%")
    print(f"Avg delivery time:       {delivery_info['avg_delivery_days']} days")
    print(f"Late delivery rate:      {delivery_info['late_delivery_pct']}%")
    print(f"Delay-review corr:       {delivery_info['correlation_delay_review']}")
    print("\nTop 5 months by revenue:")
    print(monthly.sort_values("total_revenue", ascending=False).head(5).to_string(index=False))
    print("\nTop 5 categories by sales:")
    print(categories.head(5)[["product_category_name_english", "total_sales", "total_orders"]].to_string(index=False))
    print("\nTop 5 sellers (>=50 delivered orders):")
    print(sellers.head(5).to_string(index=False))

    return {
        "monthly": monthly,
        "categories": categories,
        "rfm": rfm,
        "cohort": cohort,
        "delivery_info": delivery_info,
        "sellers": sellers,
        "repeat_rate_pct": repeat_rate,
    }


if __name__ == "__main__":
    run_full_analysis()
