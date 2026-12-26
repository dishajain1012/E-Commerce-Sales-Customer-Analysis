"""
data_loader.py
--------------
Helper functions to locate, verify, load, and inspect the Brazilian
E-Commerce Public Dataset by Olist.

All file paths are resolved relative to the project root so the scripts
work consistently whether run from the terminal or from a Jupyter Notebook.
"""

from pathlib import Path
from typing import Dict, List, Tuple
import pandas as pd

# ------------------------------------------------------------------
# Project directory paths
# ------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"
SCREENSHOTS_DIR = PROJECT_ROOT / "screenshots"

KAGGLE_DATASET_URL = "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce"

# Mapping of friendly table names to the exact CSV filenames from Kaggle
RAW_FILES: Dict[str, str] = {
    "orders": "olist_orders_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "products": "olist_products_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}

# Mapping of cleaned table names written to data/processed/
PROCESSED_FILES: Dict[str, str] = {
    "orders": "orders_clean.csv",
    "customers": "customers_clean.csv",
    "order_items": "order_items_clean.csv",
    "products": "products_clean.csv",
    "payments": "payments_clean.csv",
    "reviews": "reviews_clean.csv",
    "sellers": "sellers_clean.csv",
    "geolocation": "geolocation_clean.csv",
}


def check_raw_files(data_dir: Path = RAW_DATA_DIR) -> Tuple[List[str], List[str]]:
    """
    Check which expected Olist CSV files are present in data/raw/.

    Returns:
        (found_files, missing_files) as lists of filenames.
    """
    found_files: List[str] = []
    missing_files: List[str] = []

    for filename in RAW_FILES.values():
        file_path = data_dir / filename
        if file_path.exists():
            found_files.append(filename)
        else:
            missing_files.append(filename)

    return found_files, missing_files


def load_raw_data(data_dir: Path = RAW_DATA_DIR) -> Dict[str, pd.DataFrame]:
    """
    Load all raw Olist CSV files into a dictionary of Pandas DataFrames.

    Raises:
        FileNotFoundError: If any required CSV file is missing, with clear
        download instructions for the user.
    """
    _, missing_files = check_raw_files(data_dir)
    if missing_files:
        missing_list = "\n  - ".join(missing_files)
        raise FileNotFoundError(
            f"Missing raw Olist dataset files in: {data_dir}\n"
            f"  - {missing_list}\n\n"
            f"How to download:\n"
            f"  1. Visit: {KAGGLE_DATASET_URL}\n"
            f"  2. Download and unzip the archive.\n"
            f"  3. Copy all CSV files into: {RAW_DATA_DIR}"
        )

    datasets: Dict[str, pd.DataFrame] = {}

    for table_name, filename in RAW_FILES.items():
        file_path = data_dir / filename
        # Keep zip code prefixes as strings so leading zeros are preserved
        dtype_overrides = None
        if table_name == "customers":
            dtype_overrides = {"customer_zip_code_prefix": str}
        elif table_name == "sellers":
            dtype_overrides = {"seller_zip_code_prefix": str}
        elif table_name == "geolocation":
            dtype_overrides = {"geolocation_zip_code_prefix": str}

        df = pd.read_csv(file_path, dtype=dtype_overrides)
        datasets[table_name] = df
        print(f"Loaded raw '{table_name}': {df.shape[0]:,} rows x {df.shape[1]} cols")

    return datasets


def load_processed_data(data_dir: Path = PROCESSED_DATA_DIR) -> Dict[str, pd.DataFrame]:
    """
    Load cleaned CSV files from data/processed/ with date columns parsed.
    """
    missing_files = [
        filename
        for filename in PROCESSED_FILES.values()
        if not (data_dir / filename).exists()
    ]
    if missing_files:
        missing_list = "\n  - ".join(missing_files)
        raise FileNotFoundError(
            f"Missing cleaned CSV files in: {data_dir}\n"
            f"  - {missing_list}\n\n"
            f"Run the cleaning pipeline first:\n"
            f"  python src/data_cleaning.py"
        )

    # Columns that should be parsed back into datetime objects on load
    date_columns_map = {
        "orders": [
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
        "order_items": ["shipping_limit_date"],
        "reviews": ["review_creation_date", "review_answer_timestamp"],
    }

    dtype_map = {
        "customers": {"customer_zip_code_prefix": str},
        "sellers": {"seller_zip_code_prefix": str},
        "geolocation": {"geolocation_zip_code_prefix": str},
    }

    datasets: Dict[str, pd.DataFrame] = {}

    for table_name, filename in PROCESSED_FILES.items():
        file_path = data_dir / filename
        parse_dates = date_columns_map.get(table_name, False)
        dtype_overrides = dtype_map.get(table_name)

        df = pd.read_csv(file_path, parse_dates=parse_dates, dtype=dtype_overrides)
        datasets[table_name] = df
        print(f"Loaded clean '{table_name}': {df.shape[0]:,} rows x {df.shape[1]} cols")

    return datasets


def summarize_dataset(name: str, df: pd.DataFrame) -> pd.DataFrame:
    """
    Return a concise data-quality summary table for a DataFrame showing
    each column's data type, non-null count, missing count, missing %,
    and unique values.
    """
    total_rows = len(df)
    summary_rows = []

    for col in df.columns:
        missing_count = int(df[col].isna().sum())
        missing_pct = round((missing_count / total_rows) * 100, 2) if total_rows > 0 else 0.0
        summary_rows.append(
            {
                "table": name,
                "column": col,
                "dtype": str(df[col].dtype),
                "non_null": total_rows - missing_count,
                "missing_count": missing_count,
                "missing_pct": missing_pct,
                "unique_values": int(df[col].nunique(dropna=True)),
            }
        )

    return pd.DataFrame(summary_rows)


def print_overview(datasets: Dict[str, pd.DataFrame]) -> None:
    """Print row count, column count, duplicate rows, and total nulls for each table."""
    print("\n" + "=" * 72)
    print(f"{'TABLE':<22} {'ROWS':>10} {'COLS':>6} {'DUPLICATES':>12} {'TOTAL NULLS':>12}")
    print("-" * 72)
    for name, df in datasets.items():
        dup_count = int(df.duplicated().sum())
        null_count = int(df.isna().sum().sum())
        print(f"{name:<22} {len(df):>10,} {df.shape[1]:>6} {dup_count:>12,} {null_count:>12,}")
    print("=" * 72 + "\n")


if __name__ == "__main__":
    found, missing = check_raw_files()
    print(f"Found {len(found)}/{len(RAW_FILES)} raw CSV files in {RAW_DATA_DIR}")
    if missing:
        print("Missing files:")
        for f in missing:
            print(f"  - {f}")
        print(f"\nDownload from: {KAGGLE_DATASET_URL}")
    else:
        raw_tables = load_raw_data()
        print_overview(raw_tables)
