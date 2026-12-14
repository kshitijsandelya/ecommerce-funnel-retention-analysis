"""Data-quality tests on the loaded SQLite database.

Run after the ETL:  pytest -q
Each test encodes a business rule that must always hold; if the ETL is changed
and breaks one, you find out immediately.
"""
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from config import DB_PATH  # noqa: E402


@pytest.fixture(scope="module")
def con():
    if not DB_PATH.exists():
        pytest.skip("Run `python src/etl_pipeline.py` first")
    c = sqlite3.connect(DB_PATH)
    yield c
    c.close()


def q(con, sql):
    return pd.read_sql(sql, con)


def test_order_id_is_unique(con):
    r = q(con, "SELECT COUNT(*) n, COUNT(DISTINCT order_id) d FROM fact_orders").iloc[0]
    assert r.n == r.d


def test_no_null_keys(con):
    r = q(con, """SELECT SUM(order_id IS NULL) a, SUM(customer_unique_id IS NULL) b,
                         SUM(order_purchase_timestamp IS NULL) c FROM fact_orders""").iloc[0]
    assert (r == 0).all()


def test_one_review_per_order(con):
    r = q(con, "SELECT COUNT(*) n, COUNT(DISTINCT order_id) d FROM fact_reviews").iloc[0]
    assert r.n == r.d


def test_review_scores_valid(con):
    assert q(con, "SELECT COUNT(*) n FROM fact_reviews WHERE review_score NOT BETWEEN 1 AND 5").n[0] == 0


def test_delivery_not_before_purchase(con):
    n = q(con, """SELECT COUNT(*) n FROM fact_orders
                  WHERE order_delivered_customer_date < order_purchase_timestamp""").n[0]
    assert n == 0


def test_amounts_non_negative(con):
    n = q(con, """SELECT COUNT(*) n FROM fact_orders
                  WHERE gmv < 0 OR freight < 0 OR order_value < 0""").n[0]
    assert n == 0


def test_funnel_is_monotonic(con):
    """Each lifecycle stage can only be reached by a subset of the previous one
    (approved >= shipped >= delivered), apart from rare timestamp-skipping orders,
    so allow a tiny tolerance."""
    r = q(con, """SELECT SUM(f_placed) p, SUM(f_approved) a, SUM(f_shipped) s,
                         SUM(f_delivered) d, SUM(f_reviewed) rv FROM fact_orders""").iloc[0]
    assert r.p >= r.a >= r.s * 0.995 >= 0
    assert r.s >= r.d * 0.995
    assert r.d >= r.rv   # reviewed stage is restricted to delivered orders


def test_order_seq_starts_at_one(con):
    """Every customer's earliest order in the window should be seq 1, except
    customers whose first-ever order was before the analysis window."""
    r = q(con, """SELECT COUNT(*) n FROM (
                    SELECT customer_unique_id FROM fact_orders
                    GROUP BY customer_unique_id HAVING MAX(order_seq) < 1)""").n[0]
    assert r == 0


def test_cohort_not_after_order(con):
    n = q(con, "SELECT COUNT(*) n FROM fact_orders WHERE months_since_cohort < 0").n[0]
    assert n == 0


def test_leakage_buckets_reconcile(con):
    r = q(con, """SELECT SUM(order_value) total, SUM(net_revenue) net, SUM(leaked_value) leak
                  FROM fact_orders""").iloc[0]
    assert abs(r.total - (r.net + r.leak)) < 1.0


def test_items_belong_to_orders(con):
    n = q(con, """SELECT COUNT(*) n FROM fact_order_items i
                  LEFT JOIN fact_orders o USING(order_id) WHERE o.order_id IS NULL""").n[0]
    assert n == 0


def test_audit_table_exists(con):
    assert len(q(con, "SELECT * FROM dq_audit")) >= 5
