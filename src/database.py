"""
database.py
-----------
Handles PostgreSQL connection setup, schema creation, loading cleaned CSV
files into PostgreSQL, and executing SQL analysis files.

Before running this script:
  1. Create a PostgreSQL database named 'ecommerce_analytics'.
  2. Copy '.env.example' to '.env' and enter your PostgreSQL password.
  3. Ensure cleaned CSV files exist in data/processed/.
"""

import argparse
import os
from pathlib import Path
from typing import Dict
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, URL

from data_loader import PROCESSED_DATA_DIR, PROCESSED_FILES, PROJECT_ROOT

# Load credentials from .env in the project root
load_dotenv(PROJECT_ROOT / ".env")

SQL_DIR = PROJECT_ROOT / "sql"

# Table load order respects foreign keys: parent tables before child tables
LOAD_ORDER = [
    "geolocation",
    "customers",
    "sellers",
    "products",
    "orders",
    "order_items",
    "payments",
    "reviews",
]

# Optional analytical summary tables exported by src/analysis.py
ANALYTICS_TABLES: Dict[str, str] = {
    "rfm_segments": "rfm_segments.csv",
    "cohort_retention": "cohort_retention.csv",
    "monthly_sales_summary": "monthly_sales_summary.csv",
}


def get_db_engine() -> Engine:
    """
    Create and return a SQLAlchemy engine using credentials from .env.
    """
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = int(os.getenv("DB_PORT", "5432"))
    db_name = os.getenv("DB_NAME", "ecommerce_analytics")
    db_user = os.getenv("DB_USER", "postgres")
    db_password = os.getenv("DB_PASSWORD")

    if not db_password or db_password == "your_password_here":
        raise ValueError(
            "PostgreSQL password is not configured.\n"
            "Copy '.env.example' to '.env' and set DB_PASSWORD to your real password."
        )

    connection_url = URL.create(
        drivername="postgresql+psycopg2",
        username=db_user,
        password=db_password,
        host=db_host,
        port=db_port,
        database=db_name,
    )
    return create_engine(connection_url)


def test_connection(engine: Engine) -> bool:
    """Check whether we can connect to PostgreSQL cleanly."""
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT current_database(), version();")).fetchone()
            print(f"Connected to database: {result[0]}")
            print(f"PostgreSQL version: {result[1].split(',')[0]}")
            return True
    except Exception as exc:
        print(f"Database connection failed: {exc}")
        return False


def execute_sql_file(engine: Engine, sql_path: Path) -> None:
    """Execute a DDL/DML SQL script file (e.g., table creation)."""
    if not sql_path.exists():
        raise FileNotFoundError(f"SQL file not found: {sql_path}")

    sql_content = sql_path.read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.execute(text(sql_content))
    print(f"Executed SQL script: {sql_path.name}")


def create_schema(engine: Engine) -> None:
    """Create all PostgreSQL tables defined in sql/01_create_tables.sql."""
    schema_file = SQL_DIR / "01_create_tables.sql"
    execute_sql_file(engine, schema_file)


def load_csvs_to_postgres(
    engine: Engine,
    processed_dir: Path = PROCESSED_DATA_DIR,
    chunksize: int = 5000,
) -> None:
    """
    Truncate target tables and load all cleaned CSV files in foreign-key-safe order.
    """
    # Check that all required processed CSVs exist before modifying database tables
    missing = [
        PROCESSED_FILES[name]
        for name in LOAD_ORDER
        if not (processed_dir / PROCESSED_FILES[name]).exists()
    ]
    if missing:
        raise FileNotFoundError(
            "Missing cleaned CSV files in data/processed/:\n  - "
            + "\n  - ".join(missing)
            + "\nRun 'python src/data_cleaning.py' first."
        )

    # Clear existing data in child-to-parent order so reloads are repeatable
    with engine.begin() as conn:
        for table_name in reversed(LOAD_ORDER):
            conn.execute(text(f"TRUNCATE TABLE {table_name} CASCADE;"))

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

    for table_name in LOAD_ORDER:
        csv_path = processed_dir / PROCESSED_FILES[table_name]
        df = pd.read_csv(
            csv_path,
            parse_dates=date_columns_map.get(table_name, False),
            dtype=dtype_map.get(table_name),
        )

        # Ensure boolean column loads cleanly as SQL BOOLEAN
        if table_name == "orders" and "is_late" in df.columns:
            df["is_late"] = df["is_late"].astype("boolean")

        # Use PostgreSQL COPY for fast, reliable bulk loading (avoids slow
        # multi-row INSERTs and PostgreSQL's 65,535 bind-parameter limit).
        import io
        csv_buffer = io.StringIO()
        df.to_csv(csv_buffer, index=False, header=False)
        csv_buffer.seek(0)

        columns = ", ".join(df.columns)
        raw_conn = engine.raw_connection()
        try:
            with raw_conn.cursor() as cursor:
                cursor.copy_expert(
                    f"COPY {table_name} ({columns}) FROM STDIN WITH (FORMAT CSV, NULL '')",
                    csv_buffer,
                )
            raw_conn.commit()
        except Exception:
            raw_conn.rollback()
            raise
        finally:
            raw_conn.close()

        print(f"Loaded table '{table_name}': {len(df):,} rows")


def load_analytics_tables_to_postgres(
    engine: Engine,
    processed_dir: Path = PROCESSED_DATA_DIR,
) -> None:
    """
    Load optional analytical tables generated by src/analysis.py
    (rfm_segments, cohort_retention, monthly_sales_summary) for Power BI.
    """
    for table_name, filename in ANALYTICS_TABLES.items():
        csv_path = processed_dir / filename
        if not csv_path.exists():
            print(f"Skipping '{table_name}' ({filename} not generated yet).")
            continue

        df = pd.read_csv(csv_path)
        df.to_sql(
            name=table_name,
            con=engine,
            if_exists="replace",
            index=False,
            chunksize=5000,
        )
        print(f"Loaded analytics table '{table_name}': {len(df):,} rows")


def verify_row_counts(engine: Engine) -> pd.DataFrame:
    """Query row counts for every core table to confirm the load succeeded."""
    rows = []
    with engine.connect() as conn:
        for table_name in LOAD_ORDER:
            count = conn.execute(text(f"SELECT COUNT(*) FROM {table_name};")).scalar()
            rows.append({"table_name": table_name, "row_count": count})
    summary = pd.DataFrame(rows)
    print("\n--- PostgreSQL Table Row Counts ---")
    print(summary.to_string(index=False))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Manage PostgreSQL schema and data loading for E-Commerce Analytics."
    )
    parser.add_argument(
        "--step",
        choices=["test", "setup", "load", "analytics", "verify", "all"],
        default="all",
        help="Which database step to run (default: all).",
    )
    args = parser.parse_args()

    engine = get_db_engine()
    if not test_connection(engine):
        return

    if args.step in ("setup", "all"):
        create_schema(engine)
    if args.step in ("load", "all"):
        load_csvs_to_postgres(engine)
    if args.step in ("analytics", "all"):
        load_analytics_tables_to_postgres(engine)
    if args.step in ("verify", "all"):
        verify_row_counts(engine)


if __name__ == "__main__":
    main()
