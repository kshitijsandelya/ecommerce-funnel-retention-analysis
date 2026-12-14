"""ETL pipeline: raw Olist CSVs -> cleaned star schema in SQLite.

Run:  python src/etl_pipeline.py

Steps (each one is logged in the data-quality audit so you can show
before/after numbers in an interview):
  1. Load + parse dates
  2. Clean each table (dedupe, fix impossible values, translate categories)
  3. Engineer features (delivery delay, cohort month, basket size, ...)
  4. Build star schema tables and load them into SQLite
  5. Export slim CSVs for Power BI / Tableau / the Streamlit app
"""
import json
import sqlite3

import numpy as np
import pandas as pd

from config import (ANALYSIS_END, ANALYSIS_START, DB_PATH, EXPORT_DIR,
                    PROCESSED_DIR, RAW_DIR, REQUIRED_FILES)

audit: list[dict] = []


def log(step: str, table: str, before: int, after: int, note: str = "") -> None:
    audit.append({"step": step, "table": table, "rows_before": int(before),
                  "rows_after": int(after), "rows_affected": int(before - after),
                  "note": note})
    print(f"[{step:<28}] {table:<14} {before:>8,} -> {after:>8,}  {note}")


def log_flag(step: str, table: str, n: int, total: int, note: str) -> None:
    """For issues we fix/flag without dropping rows."""
    audit.append({"step": step, "table": table, "rows_before": int(total),
                  "rows_after": int(total), "rows_affected": int(n), "note": note})
    print(f"[{step:<28}] {table:<14} {n:>8,} of {total:,} rows  {note}")


# 1. LOAD
def load_raw():
    missing = [f for f in REQUIRED_FILES if not (RAW_DIR / f).exists()]
    if missing:
        raise FileNotFoundError(
            f"Missing files in {RAW_DIR}: {missing}\n"
            "Download the Olist dataset (see SETUP_GUIDE.md) and put the CSVs in data/raw/.")
    date_cols = ["order_purchase_timestamp", "order_approved_at",
                 "order_delivered_carrier_date", "order_delivered_customer_date",
                 "order_estimated_delivery_date"]
    t = {
        "orders": pd.read_csv(RAW_DIR / "olist_orders_dataset.csv", parse_dates=date_cols),
        "items": pd.read_csv(RAW_DIR / "olist_order_items_dataset.csv",
                             parse_dates=["shipping_limit_date"]),
        "payments": pd.read_csv(RAW_DIR / "olist_order_payments_dataset.csv"),
        "reviews": pd.read_csv(RAW_DIR / "olist_order_reviews_dataset.csv",
                               parse_dates=["review_creation_date", "review_answer_timestamp"]),
        "customers": pd.read_csv(RAW_DIR / "olist_customers_dataset.csv",
                                 dtype={"customer_zip_code_prefix": str}),
        "products": pd.read_csv(RAW_DIR / "olist_products_dataset.csv"),
        "sellers": pd.read_csv(RAW_DIR / "olist_sellers_dataset.csv",
                               dtype={"seller_zip_code_prefix": str}),
        "cat": pd.read_csv(RAW_DIR / "product_category_name_translation.csv",
                           encoding="utf-8-sig"),
    }
    return t


# 2. CLEAN
def clean(t: dict) -> dict:
    #  orders: exact duplicates + impossible timestamps 
    o = t["orders"]
    n = len(o)
    o = o.drop_duplicates()
    o = o.drop_duplicates(subset="order_id", keep="first")
    log("dedupe_orders", "orders", n, len(o))

    # Delivered orders with no delivery date can't be used for delay metrics.
    mask = (o.order_status == "delivered") & o.order_delivered_customer_date.isna()
    log_flag("delivered_missing_date", "orders", mask.sum(), len(o),
             "status=delivered but no delivery timestamp (excluded from delay metrics)")

    # A delivery/carrier timestamp BEFORE the purchase is impossible -> set to NaT.
    bad_cust = o.order_delivered_customer_date < o.order_purchase_timestamp
    bad_carr = o.order_delivered_carrier_date < o.order_purchase_timestamp
    o.loc[bad_cust, "order_delivered_customer_date"] = pd.NaT
    o.loc[bad_carr, "order_delivered_carrier_date"] = pd.NaT
    log_flag("impossible_timestamps", "orders", int(bad_cust.sum() + bad_carr.sum()), len(o),
             "delivery/carrier date before purchase date set to NULL")
    t["orders"] = o

    #  reviews: several reviews per order -> keep the latest one
    r = t["reviews"]
    n = len(r)
    r = r.drop_duplicates(subset=["review_id", "order_id"])
    r = (r.sort_values("review_answer_timestamp")
           .drop_duplicates(subset="order_id", keep="last"))
    r = r[r.review_score.between(1, 5)]
    log("dedupe_reviews", "reviews", n, len(r), "kept latest review per order")
    t["reviews"] = r

    #  payments: undefined type rows 
    p = t["payments"]
    n = len(p)
    p = p[p.payment_type != "not_defined"]
    log("drop_undefined_payment", "payments", n, len(p), "payment_type = not_defined")
    zero = (p.payment_value == 0).sum()
    log_flag("zero_value_payments", "payments", zero, len(p), "kept (mostly voucher adjustments)")
    t["payments"] = p

    #  items: negative prices are impossible 
    i = t["items"]
    n = len(i)
    i = i[(i.price >= 0) & (i.freight_value >= 0)]
    log("drop_negative_amounts", "items", n, len(i))
    t["items"] = i

    #  products: Portuguese -> English category names 
    pr = t["products"].merge(t["cat"], on="product_category_name", how="left")
    miss = pr.product_category_name_english.isna().sum()
    pr["category"] = pr.product_category_name_english.fillna(
        pr.product_category_name).fillna("unknown")
    log_flag("category_translation", "products", miss, len(pr),
             "no English name (nulls or 2 untranslated categories) -> kept Portuguese / 'unknown'")
    t["products"] = pr[["product_id", "category", "product_weight_g", "product_photos_qty"]]

    #  customers: duplicates 
    c = t["customers"]
    n = len(c)
    c = c.drop_duplicates(subset="customer_id")
    c["customer_city"] = c.customer_city.str.title()
    log("dedupe_customers", "customers", n, len(c))
    t["customers"] = c
    return t


# 3. FEATURE ENGINEERING
def build_fact_orders(t: dict) -> pd.DataFrame:
    o, c, i, p, r = t["orders"], t["customers"], t["items"], t["payments"], t["reviews"]

    # Attach the REAL customer identity (customer_unique_id). In Olist, customer_id
    # is regenerated for every order, so repeat buyers are only visible here.
    o = o.merge(c[["customer_id", "customer_unique_id", "customer_state", "customer_city"]],
                on="customer_id", how="left")

    # Order sequence + cohort use the FULL history, before we trim the date window,
    # otherwise a 2016 customer buying again in 2017 would be mislabelled "new".
    o = o.sort_values(["customer_unique_id", "order_purchase_timestamp"])
    o["order_seq"] = o.groupby("customer_unique_id").cumcount() + 1
    first_ts = o.groupby("customer_unique_id").order_purchase_timestamp.transform("min")
    o["first_purchase_ts"] = first_ts
    o["cohort_month"] = first_ts.dt.to_period("M").dt.to_timestamp()
    o["order_month"] = o.order_purchase_timestamp.dt.to_period("M").dt.to_timestamp()
    o["months_since_cohort"] = ((o.order_month.dt.year - o.cohort_month.dt.year) * 12 +
                                (o.order_month.dt.month - o.cohort_month.dt.month))
    # Did this customer ever come back within 180 days of the first order?
    nxt = o.groupby("customer_unique_id").order_purchase_timestamp.shift(-1)
    gap = (nxt - o.order_purchase_timestamp).dt.days
    o["days_to_next_order"] = gap

    # items -> order level
    ia = i.groupby("order_id").agg(
        gmv=("price", "sum"), freight=("freight_value", "sum"),
        basket_size=("order_item_id", "count"), n_sellers=("seller_id", "nunique")
    ).reset_index()
    # payments -> order level (primary method = the one paying the most)
    p_sorted = p.sort_values(["order_id", "payment_value"], ascending=[True, False])
    prim = p_sorted.drop_duplicates("order_id")[["order_id", "payment_type"]]
    pa = p.groupby("order_id").agg(
        payment_value=("payment_value", "sum"),
        installments=("payment_installments", "max"),
        n_payment_methods=("payment_type", "nunique")).reset_index().merge(prim, on="order_id")

    f = (o.merge(ia, on="order_id", how="left")
          .merge(pa, on="order_id", how="left")
          .merge(r[["order_id", "review_score"]], on="order_id", how="left"))

    f[["gmv", "freight"]] = f[["gmv", "freight"]].fillna(0)
    f["basket_size"] = f.basket_size.fillna(0).astype(int)
    # order_value = what the customer was charged. Orders with no items (mostly
    # unavailable/canceled) fall back to the payment amount so they aren't $0.
    items_total = f.gmv + f.freight
    f["order_value"] = np.where(items_total > 0, items_total, f.payment_value.fillna(0))
    f["value_source"] = np.where(items_total > 0, "items", "payment_fallback")

    # delivery metrics (only meaningful for delivered orders with a date)
    deliv = f.order_delivered_customer_date
    f["delivery_days"] = (deliv - f.order_purchase_timestamp).dt.total_seconds() / 86400
    f["delivery_delay_days"] = (deliv - f.order_estimated_delivery_date).dt.total_seconds() / 86400
    f["is_late"] = np.where(deliv.notna(), (f.delivery_delay_days > 0).astype(float), np.nan)

    f["is_delivered"] = (f.order_status == "delivered").astype(int)
    f["net_revenue"] = np.where(f.is_delivered == 1, f.order_value, 0.0)

    # revenue leakage bucket
    f["leakage_bucket"] = np.select(
        [f.order_status == "delivered", f.order_status == "canceled",
         f.order_status == "unavailable"],
        ["None (delivered)", "Canceled", "Unavailable"],
        default="Stuck in pipeline")
    f["leaked_value"] = np.where(f.leakage_bucket == "None (delivered)", 0.0, f.order_value)
    # "At-risk": delivered LATE and the customer left a 1-2 star review.
    f["at_risk_value"] = np.where((f.is_late == 1) & (f.review_score <= 2), f.order_value, 0.0)

    # funnel stage flags (order lifecycle)
    f["f_placed"] = 1
    f["f_approved"] = f.order_approved_at.notna().astype(int)
    f["f_shipped"] = f.order_delivered_carrier_date.notna().astype(int)
    f["f_delivered"] = f.order_delivered_customer_date.notna().astype(int)
    # Final stage = delivered AND reviewed. (Plain "has a review" would exceed the
    # delivered count, because some customers review canceled/undelivered orders.)
    f["f_reviewed"] = ((f.f_delivered == 1) & f.review_score.notna()).astype(int)

    # Repeat flag for first orders: another order within the window
    f["repeat_180d"] = ((f.days_to_next_order <= 180).astype(int))

    # trim to analysis window AFTER computing history-dependent fields
    n = len(f)
    f = f[(f.order_purchase_timestamp >= ANALYSIS_START) &
          (f.order_purchase_timestamp < pd.Timestamp(ANALYSIS_END) + pd.Timedelta(days=1))]
    log("analysis_window", "fact_orders", n, len(f), f"kept {ANALYSIS_START}..{ANALYSIS_END}")
    f["purchase_date"] = f.order_purchase_timestamp.dt.normalize()
    return f.reset_index(drop=True)


def build_dim_date(start="2017-01-01", end="2018-12-31") -> pd.DataFrame:
    d = pd.DataFrame({"date": pd.date_range(start, end)})
    d["date_key"] = d.date.dt.strftime("%Y%m%d").astype(int)
    d["year"] = d.date.dt.year
    d["quarter"] = d.date.dt.quarter
    d["month"] = d.date.dt.month
    d["month_name"] = d.date.dt.strftime("%b")
    d["year_month"] = d.date.dt.strftime("%Y-%m")
    d["day_of_week"] = d.date.dt.day_name()
    d["is_weekend"] = d.date.dt.dayofweek.isin([5, 6]).astype(int)
    return d


# 4. LOAD TO SQLITE + EXPORTS
def to_sql_frame(df: pd.DataFrame) -> pd.DataFrame:
    """SQLite stores datetimes as text; keep a consistent ISO format."""
    df = df.copy()
    for col in df.select_dtypes(include=["datetime"]).columns:
        df[col] = df[col].dt.strftime("%Y-%m-%d %H:%M:%S")
    return df


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)

    t = clean(load_raw())
    f = build_fact_orders(t)
    keep = set(f.order_id)

    fact_items = t["items"][t["items"].order_id.isin(keep)].copy()
    fact_pay = t["payments"][t["payments"].order_id.isin(keep)].copy()
    fact_rev = t["reviews"][t["reviews"].order_id.isin(keep)].copy()
    dim_customers = (f.drop_duplicates("customer_id")
                      [["customer_id", "customer_unique_id", "customer_city", "customer_state"]])
    dim_products = t["products"]
    dim_sellers = t["sellers"]
    dim_date = build_dim_date()

    order_cols = [
        "order_id", "customer_id", "customer_unique_id", "customer_state", "order_status",
        "order_purchase_timestamp", "purchase_date", "order_month", "cohort_month",
        "months_since_cohort", "order_seq", "days_to_next_order", "repeat_180d",
        "order_approved_at", "order_delivered_carrier_date", "order_delivered_customer_date",
        "order_estimated_delivery_date", "delivery_days", "delivery_delay_days", "is_late",
        "gmv", "freight", "order_value", "value_source", "net_revenue", "basket_size",
        "n_sellers", "payment_type", "installments", "n_payment_methods", "payment_value",
        "review_score", "leakage_bucket", "leaked_value", "at_risk_value",
        "f_placed", "f_approved", "f_shipped", "f_delivered", "f_reviewed", "is_delivered",
    ]
    fact_orders = f[order_cols]

    if DB_PATH.exists():
        DB_PATH.unlink()
    con = sqlite3.connect(DB_PATH)
    tables = {
        "dim_customers": dim_customers, "dim_products": dim_products,
        "dim_sellers": dim_sellers, "dim_date": dim_date,
        "fact_orders": fact_orders, "fact_order_items": fact_items,
        "fact_payments": fact_pay, "fact_reviews": fact_rev,
    }
    for name, df in tables.items():
        to_sql_frame(df).to_sql(name, con, index=False)
        print(f"loaded {name:<18}{len(df):>9,} rows")
    con.executescript("""
        CREATE UNIQUE INDEX ix_fo_order ON fact_orders(order_id);
        CREATE INDEX ix_fo_cust ON fact_orders(customer_unique_id);
        CREATE INDEX ix_fo_month ON fact_orders(order_month);
        CREATE INDEX ix_fi_order ON fact_order_items(order_id);
        CREATE INDEX ix_fp_order ON fact_payments(order_id);
    """)
    pd.DataFrame(audit).to_sql("dq_audit", con, index=False)
    con.commit()
    con.close()

    # - exports for BI tools + the deployable dashboard --
    star_dir = EXPORT_DIR / "star_schema"
    star_dir.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        to_sql_frame(df).to_csv(star_dir / f"{name}.csv", index=False)
    # slim, compressed order table that the Streamlit app reads (no raw data needed)
    slim_cols = [
        "order_id", "customer_unique_id", "customer_state", "order_status", "purchase_date",
        "order_month", "cohort_month", "months_since_cohort", "order_seq", "repeat_180d",
        "delivery_days", "delivery_delay_days", "is_late", "gmv", "freight", "order_value",
        "net_revenue", "basket_size", "payment_type", "installments", "review_score",
        "leakage_bucket", "leaked_value", "at_risk_value", "f_placed", "f_approved",
        "f_shipped", "f_delivered", "f_reviewed", "is_delivered",
    ]
    slim = to_sql_frame(fact_orders[slim_cols]).round(2)
    # long hex IDs dominate file size; integer codes keep the same analysis power
    slim["customer_code"] = pd.factorize(slim.customer_unique_id)[0]
    slim = slim.drop(columns=["order_id", "customer_unique_id"])
    for c in ["purchase_date", "order_month", "cohort_month"]:
        slim[c] = slim[c].str[:10]
    slim.to_csv(EXPORT_DIR / "dashboard_orders.csv.gz", index=False, compression="gzip")
    (PROCESSED_DIR / "audit_log.json").write_text(json.dumps(audit, indent=2))
    print("\nETL complete ->", DB_PATH)


if __name__ == "__main__":
    main()
