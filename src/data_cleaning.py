"""
data_cleaning.py
----------------
Cleans, validates, standardizes, and exports all Olist tables from
data/raw/ into data/processed/.

Each cleaning function handles one table clearly so you can easily
explain every decision (e.g., why we keep customer_unique_id, why we
aggregate geolocation, how we handle missing delivery dates) during
a technical interview.
"""

from pathlib import Path
from typing import Dict
import numpy as np
import pandas as pd

from data_loader import (
    PROCESSED_DATA_DIR,
    PROCESSED_FILES,
    RAW_DATA_DIR,
    load_raw_data,
)


def _standardize_text(series: pd.Series, case: str = "lower") -> pd.Series:
    """Trim extra whitespace and apply consistent letter casing to a text column."""
    cleaned = series.astype("string").str.strip()
    if case == "lower":
        return cleaned.str.lower()
    if case == "upper":
        return cleaned.str.upper()
    return cleaned


def clean_orders(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean the orders table:
    - Remove exact duplicate rows and duplicate order_ids.
    - Convert all 5 timestamp columns to datetime.
    - Drop rows missing essential keys (order_id, customer_id, order_purchase_timestamp).
    - Add practical delivery metrics for SQL and Power BI:
        * delivery_days: actual days from purchase to customer delivery
        * estimated_delivery_days: promised days from purchase to estimate
        * delay_days: actual minus estimated (> 0 means late)
        * is_late: boolean flag for late deliveries
        * order_year, order_month (YYYY-MM)
    - Nullify impossible delivery dates (where delivered date < purchase date).
    """
    orders = df.copy()
    initial_rows = len(orders)

    orders = orders.drop_duplicates()
    orders = orders.drop_duplicates(subset=["order_id"], keep="first")

    # Convert timestamp strings to proper datetime values
    date_cols = [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ]
    for col in date_cols:
        orders[col] = pd.to_datetime(orders[col], errors="coerce")

    # Drop rows missing core identifiers or purchase timestamp
    orders = orders.dropna(subset=["order_id", "customer_id", "order_purchase_timestamp"])
    orders["order_status"] = _standardize_text(orders["order_status"], case="lower")

    # Guard against impossible timestamps (delivered before purchased)
    invalid_delivery = (
        orders["order_delivered_customer_date"].notna()
        & (orders["order_delivered_customer_date"] < orders["order_purchase_timestamp"])
    )
    if invalid_delivery.sum() > 0:
        print(f"  [orders] Nullified {int(invalid_delivery.sum())} delivery dates earlier than purchase date.")
        orders.loc[invalid_delivery, "order_delivered_customer_date"] = pd.NaT

    # Calculate delivery timing metrics (in full/fractional days)
    orders["delivery_days"] = (
        orders["order_delivered_customer_date"] - orders["order_purchase_timestamp"]
    ).dt.total_seconds() / 86400.0
    orders["delivery_days"] = orders["delivery_days"].round(2)

    orders["estimated_delivery_days"] = (
        orders["order_estimated_delivery_date"] - orders["order_purchase_timestamp"]
    ).dt.total_seconds() / 86400.0
    orders["estimated_delivery_days"] = orders["estimated_delivery_days"].round(2)

    orders["delay_days"] = (
        orders["order_delivered_customer_date"] - orders["order_estimated_delivery_date"]
    ).dt.total_seconds() / 86400.0
    orders["delay_days"] = orders["delay_days"].round(2)

    # Mark delivered orders arriving strictly after the estimated delivery date
    orders["is_late"] = np.where(
        orders["order_delivered_customer_date"].notna()
        & orders["order_estimated_delivery_date"].notna(),
        orders["delay_days"] > 0,
        np.nan,
    )

    orders["order_year"] = orders["order_purchase_timestamp"].dt.year
    orders["order_month"] = orders["order_purchase_timestamp"].dt.to_period("M").astype(str)

    print(f"[orders] Cleaned: {initial_rows:,} -> {len(orders):,} rows")
    return orders


def clean_customers(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean the customers table:
    - Important Olist detail: customer_id changes per ORDER, while
      customer_unique_id identifies the actual PERSON across orders.
      We keep both columns intact so repeat-purchase analysis is accurate.
    - Standardize city (lowercase) and state (uppercase).
    - Zero-pad zip code prefixes to 5 characters.
    """
    customers = df.copy()
    initial_rows = len(customers)

    customers = customers.drop_duplicates(subset=["customer_id"], keep="first")
    customers = customers.dropna(subset=["customer_id", "customer_unique_id"])

    customers["customer_zip_code_prefix"] = (
        customers["customer_zip_code_prefix"].astype(str).str.strip().str.zfill(5)
    )
    customers["customer_city"] = _standardize_text(customers["customer_city"], case="lower")
    customers["customer_state"] = _standardize_text(customers["customer_state"], case="upper")

    print(f"[customers] Cleaned: {initial_rows:,} -> {len(customers):,} rows")
    return customers


def clean_order_items(df: pd.DataFrame, valid_order_ids: set) -> pd.DataFrame:
    """
    Clean the order_items table:
    - Remove duplicate (order_id, order_item_id) rows.
    - Keep only items belonging to valid orders.
    - Convert shipping_limit_date to datetime.
    - Remove invalid negative/zero prices and negative freight values.
    - Create item_total_value = price + freight_value.
    """
    items = df.copy()
    initial_rows = len(items)

    items = items.drop_duplicates(subset=["order_id", "order_item_id"], keep="first")
    items = items[items["order_id"].isin(valid_order_ids)]

    items["shipping_limit_date"] = pd.to_datetime(items["shipping_limit_date"], errors="coerce")
    items["price"] = pd.to_numeric(items["price"], errors="coerce")
    items["freight_value"] = pd.to_numeric(items["freight_value"], errors="coerce")

    items = items.dropna(subset=["order_id", "product_id", "seller_id", "price", "freight_value"])
    items = items[(items["price"] > 0) & (items["freight_value"] >= 0)]

    items["item_total_value"] = (items["price"] + items["freight_value"]).round(2)

    print(f"[order_items] Cleaned: {initial_rows:,} -> {len(items):,} rows")
    return items


def clean_products(df: pd.DataFrame, translation_df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean the products table:
    - Fix Olist's original typo in column names ('lenght' -> 'length').
    - Map Portuguese category names to English using the translation file.
    - Fill missing category names with 'unknown'.
    - Fill missing numeric product attributes with their column median.
    """
    products = df.copy()
    translation = translation_df.copy()
    initial_rows = len(products)

    # Fix typos in raw column names for readability in SQL & Power BI
    products = products.rename(
        columns={
            "product_name_lenght": "product_name_length",
            "product_description_lenght": "product_description_length",
        }
    )

    products = products.drop_duplicates(subset=["product_id"], keep="first")
    products = products.dropna(subset=["product_id"])

    translation["product_category_name"] = _standardize_text(
        translation["product_category_name"], case="lower"
    )
    translation["product_category_name_english"] = _standardize_text(
        translation["product_category_name_english"], case="lower"
    )
    translation = translation.drop_duplicates(subset=["product_category_name"], keep="first")

    products["product_category_name"] = _standardize_text(
        products["product_category_name"], case="lower"
    )

    # Left join so we never lose products without a translation entry
    products = products.merge(
        translation[["product_category_name", "product_category_name_english"]],
        on="product_category_name",
        how="left",
    )

    # Fill missing category labels clearly
    products["product_category_name"] = products["product_category_name"].fillna("unknown")
    products["product_category_name_english"] = products[
        "product_category_name_english"
    ].fillna(products["product_category_name"])

    # Fill missing numeric measurements with the median (robust to outliers)
    numeric_cols = [
        "product_name_length",
        "product_description_length",
        "product_photos_qty",
        "product_weight_g",
        "product_length_cm",
        "product_height_cm",
        "product_width_cm",
    ]
    for col in numeric_cols:
        if col in products.columns:
            products[col] = pd.to_numeric(products[col], errors="coerce")
            median_value = products[col].median()
            products[col] = products[col].fillna(median_value)

    print(f"[products] Cleaned: {initial_rows:,} -> {len(products):,} rows")
    return products


def clean_payments(df: pd.DataFrame, valid_order_ids: set) -> pd.DataFrame:
    """
    Clean the payments table:
    - Remove exact duplicate rows and duplicate (order_id, payment_sequential) keys.
    - Keep only payments for valid orders.
    - Remove negative payment values and 'not_defined' zero-value records.
    - Ensure payment_installments is at least 1 where applicable.
    """
    payments = df.copy()
    initial_rows = len(payments)

    payments = payments.drop_duplicates(
        subset=["order_id", "payment_sequential"], keep="first"
    )
    payments = payments[payments["order_id"].isin(valid_order_ids)]

    payments["payment_type"] = _standardize_text(payments["payment_type"], case="lower")
    payments["payment_value"] = pd.to_numeric(payments["payment_value"], errors="coerce")
    payments["payment_installments"] = pd.to_numeric(
        payments["payment_installments"], errors="coerce"
    ).fillna(1).astype(int)

    payments = payments.dropna(subset=["order_id", "payment_type", "payment_value"])
    payments = payments[payments["payment_value"] >= 0]

    # Remove placeholder 'not_defined' entries that have zero value
    not_defined_zero = (payments["payment_type"] == "not_defined") & (payments["payment_value"] == 0)
    payments = payments[~not_defined_zero]

    print(f"[payments] Cleaned: {initial_rows:,} -> {len(payments):,} rows")
    return payments


def clean_reviews(df: pd.DataFrame, valid_order_ids: set) -> pd.DataFrame:
    """
    Clean the reviews table:
    - Parse creation and answer timestamps.
    - Keep only reviews belonging to valid orders.
    - Validate review_score is between 1 and 5.
    - Deduplicate on (review_id, order_id), keeping the latest answered review.
    - Fill missing comment titles/messages with empty strings so text checks are safe.
    """
    reviews = df.copy()
    initial_rows = len(reviews)

    reviews["review_creation_date"] = pd.to_datetime(
        reviews["review_creation_date"], errors="coerce"
    )
    reviews["review_answer_timestamp"] = pd.to_datetime(
        reviews["review_answer_timestamp"], errors="coerce"
    )
    reviews["review_score"] = pd.to_numeric(reviews["review_score"], errors="coerce")

    reviews = reviews[reviews["order_id"].isin(valid_order_ids)]
    reviews = reviews.dropna(subset=["review_id", "order_id", "review_score"])
    reviews = reviews[reviews["review_score"].between(1, 5)]
    reviews["review_score"] = reviews["review_score"].astype(int)

    # Sort so the latest review record is kept when duplicates appear
    reviews = reviews.sort_values(
        by=["review_answer_timestamp", "review_creation_date"], na_position="first"
    )
    reviews = reviews.drop_duplicates(subset=["review_id", "order_id"], keep="last")

    reviews["review_comment_title"] = reviews["review_comment_title"].fillna("").astype(str).str.strip()
    reviews["review_comment_message"] = (
        reviews["review_comment_message"].fillna("").astype(str).str.strip()
    )

    print(f"[reviews] Cleaned: {initial_rows:,} -> {len(reviews):,} rows")
    return reviews


def clean_sellers(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean the sellers table:
    - Deduplicate on seller_id.
    - Zero-pad zip code prefix to 5 digits.
    - Standardize city (lowercase) and state (uppercase).
    """
    sellers = df.copy()
    initial_rows = len(sellers)

    sellers = sellers.drop_duplicates(subset=["seller_id"], keep="first")
    sellers = sellers.dropna(subset=["seller_id"])

    sellers["seller_zip_code_prefix"] = (
        sellers["seller_zip_code_prefix"].astype(str).str.strip().str.zfill(5)
    )
    sellers["seller_city"] = _standardize_text(sellers["seller_city"], case="lower")
    sellers["seller_state"] = _standardize_text(sellers["seller_state"], case="upper")

    print(f"[sellers] Cleaned: {initial_rows:,} -> {len(sellers):,} rows")
    return sellers


def clean_geolocation(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean and aggregate the geolocation table:
    - Raw Olist geolocation contains 1M+ rows with many coordinate points per zip code.
    - Aggregating to 1 row per zip_code_prefix prevents row explosion (fan-out)
      when joining customers or sellers to geolocation in SQL or Power BI.
    """
    geo = df.copy()
    initial_rows = len(geo)

    geo["geolocation_zip_code_prefix"] = (
        geo["geolocation_zip_code_prefix"].astype(str).str.strip().str.zfill(5)
    )
    geo["geolocation_city"] = _standardize_text(geo["geolocation_city"], case="lower")
    geo["geolocation_state"] = _standardize_text(geo["geolocation_state"], case="upper")

    # Remove extreme coordinate outliers outside Brazil's approximate bounding box
    geo = geo[
        geo["geolocation_lat"].between(-35, 6)
        & geo["geolocation_lng"].between(-75, -33)
    ]

    geo_clean = (
        geo.groupby("geolocation_zip_code_prefix", as_index=False)
        .agg(
            geolocation_lat=("geolocation_lat", "mean"),
            geolocation_lng=("geolocation_lng", "mean"),
            geolocation_city=("geolocation_city", "first"),
            geolocation_state=("geolocation_state", "first"),
        )
    )
    geo_clean["geolocation_lat"] = geo_clean["geolocation_lat"].round(6)
    geo_clean["geolocation_lng"] = geo_clean["geolocation_lng"].round(6)

    print(f"[geolocation] Cleaned & aggregated: {initial_rows:,} -> {len(geo_clean):,} unique zip codes")
    return geo_clean


def run_cleaning_pipeline(
    raw_dir: Path = RAW_DATA_DIR,
    output_dir: Path = PROCESSED_DATA_DIR,
) -> Dict[str, pd.DataFrame]:
    """
    Run the complete cleaning pipeline and save cleaned CSVs to data/processed/.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    raw = load_raw_data(raw_dir)

    print("\n--- Starting Data Cleaning Pipeline ---")
    cleaned: Dict[str, pd.DataFrame] = {}

    cleaned["orders"] = clean_orders(raw["orders"])
    valid_order_ids = set(cleaned["orders"]["order_id"])

    cleaned["customers"] = clean_customers(raw["customers"])
    cleaned["sellers"] = clean_sellers(raw["sellers"])
    cleaned["products"] = clean_products(raw["products"], raw["category_translation"])
    cleaned["order_items"] = clean_order_items(raw["order_items"], valid_order_ids)
    cleaned["payments"] = clean_payments(raw["payments"], valid_order_ids)
    cleaned["reviews"] = clean_reviews(raw["reviews"], valid_order_ids)
    cleaned["geolocation"] = clean_geolocation(raw["geolocation"])

    # Ensure referential integrity for product_id and seller_id in order_items
    valid_products = set(cleaned["products"]["product_id"])
    valid_sellers = set(cleaned["sellers"]["seller_id"])
    cleaned["order_items"] = cleaned["order_items"][
        cleaned["order_items"]["product_id"].isin(valid_products)
        & cleaned["order_items"]["seller_id"].isin(valid_sellers)
    ]

    # Ensure orders reference valid customers
    valid_customers = set(cleaned["customers"]["customer_id"])
    cleaned["orders"] = cleaned["orders"][cleaned["orders"]["customer_id"].isin(valid_customers)]

    print("\n--- Saving Cleaned CSV Files ---")
    for table_name, filename in PROCESSED_FILES.items():
        output_path = output_dir / filename
        cleaned[table_name].to_csv(output_path, index=False)
        print(f"Saved: {output_path} ({len(cleaned[table_name]):,} rows)")

    print("--- Data Cleaning Completed Successfully ---\n")
    return cleaned


if __name__ == "__main__":
    run_cleaning_pipeline()
