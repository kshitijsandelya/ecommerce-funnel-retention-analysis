"""Shared paths and analysis constants for the whole project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
EXPORT_DIR = ROOT / "exports"
SQL_DIR = ROOT / "sql"
DB_PATH = PROCESSED_DIR / "olist.db"

# We analyse only months with complete, meaningful volume.
ANALYSIS_START = "2017-01-01"
ANALYSIS_END = "2018-08-31"

# A customer counts as a "repeat buyer" if they place another order within
# this many days of their first order (see docs/METRICS_GLOSSARY.md).
REPEAT_WINDOW_DAYS = 180

REQUIRED_FILES = [
    "olist_orders_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_products_dataset.csv",
    "olist_sellers_dataset.csv",
    "product_category_name_translation.csv",
]
