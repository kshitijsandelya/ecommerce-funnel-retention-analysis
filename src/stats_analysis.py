"""Hypothesis tests for the Olist analysis.

Run:  python src/stats_analysis.py
Saves results to exports/stats_results.json (the notebook and docs reuse it).

Why three tests?  Each answers a different business question with a different
tool, which is exactly how you choose a test in real work:
  1. Mann-Whitney U  -> ordinal outcome (1-5 stars), two independent groups
  2. Two-proportion z -> a yes/no outcome (repeat buyer?) in two groups
  3. Chi-square       -> two categorical variables (payment type x order outcome)
"""
import json
import sqlite3

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.proportion import confint_proportions_2indep, proportions_ztest

from config import DB_PATH, EXPORT_DIR

RNG = np.random.default_rng(42)
FOLLOWUP_CUTOFF = "2018-02-28"   # first orders up to here have a full 180-day follow-up


def load() -> pd.DataFrame:
    con = sqlite3.connect(DB_PATH)
    df = pd.read_sql("SELECT * FROM fact_orders", con)
    con.close()
    return df


def test_review_vs_delay(df: pd.DataFrame) -> dict:
    """H0: late and on-time deliveries get the same distribution of review scores."""
    d = df[(df.order_status == "delivered") & df.is_late.notna() & df.review_score.notna()]
    late = d[d.is_late == 1].review_score.to_numpy()
    ontime = d[d.is_late == 0].review_score.to_numpy()
    u, p = stats.mannwhitneyu(late, ontime, alternative="two-sided")
    # effect sizes: probability that a random late order scores HIGHER than a random on-time order
    prob_superiority = u / (len(late) * len(ontime))
    rank_biserial = 2 * prob_superiority - 1
    # bootstrap 95% CI for the difference in mean review score
    diffs = [RNG.choice(late, len(late)).mean() - RNG.choice(ontime, len(ontime)).mean()
             for _ in range(2000)]
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return {
        "test": "Mann-Whitney U (two-sided)",
        "question": "Do late deliveries get different review scores than on-time ones?",
        "n_late": int(len(late)), "n_on_time": int(len(ontime)),
        "mean_late": round(float(late.mean()), 3), "mean_on_time": round(float(ontime.mean()), 3),
        "median_late": float(np.median(late)), "median_on_time": float(np.median(ontime)),
        "mean_diff": round(float(late.mean() - ontime.mean()), 3),
        "mean_diff_ci95": [round(float(lo), 3), round(float(hi), 3)],
        "U": float(u), "p_value": float(p),
        "prob_late_scores_higher": round(float(prob_superiority), 4),
        "rank_biserial": round(float(rank_biserial), 3),
    }


def test_repeat_vs_delay(df: pd.DataFrame) -> dict:
    """H0: the 180-day repeat-purchase rate is the same after a late first delivery."""
    d = df[(df.order_seq == 1) & (df.order_status == "delivered") & df.is_late.notna() &
           (df.purchase_date <= FOLLOWUP_CUTOFF)]
    late = d[d.is_late == 1].repeat_180d
    ontime = d[d.is_late == 0].repeat_180d
    counts = np.array([late.sum(), ontime.sum()])
    nobs = np.array([len(late), len(ontime)])
    z, p = proportions_ztest(counts, nobs)
    lo, hi = confint_proportions_2indep(counts[0], nobs[0], counts[1], nobs[1],
                                        method="wald", compare="diff")
    p1, p2 = counts / nobs
    return {
        "test": "Two-proportion z-test (two-sided)",
        "question": "Are customers whose FIRST order arrived late less likely to buy again within 180 days?",
        "n_late": int(nobs[0]), "n_on_time": int(nobs[1]),
        "repeaters_late": int(counts[0]), "repeaters_on_time": int(counts[1]),
        "repeat_rate_late_pct": round(float(p1 * 100), 2),
        "repeat_rate_on_time_pct": round(float(p2 * 100), 2),
        "diff_pct_points": round(float((p1 - p2) * 100), 2),
        "diff_ci95_pct_points": [round(float(lo * 100), 2), round(float(hi * 100), 2)],
        "z": round(float(z), 3), "p_value": float(p),
        "relative_change_pct": round(float((p1 / p2 - 1) * 100), 1),
    }


def test_payment_vs_failure(df: pd.DataFrame) -> dict:
    """H0: order failure (canceled / unavailable) is independent of payment type."""
    d = df[df.payment_type.notna() & df.order_status.isin(["delivered", "canceled", "unavailable"])].copy()
    d["failed"] = d.order_status.isin(["canceled", "unavailable"]).astype(int)
    ct = pd.crosstab(d.payment_type, d.failed)
    chi2, p, dof, _ = stats.chi2_contingency(ct)
    n = ct.to_numpy().sum()
    cramers_v = np.sqrt(chi2 / (n * (min(ct.shape) - 1)))
    rates = (d.groupby("payment_type").failed.agg(["mean", "sum", "count"])
               .rename(columns={"mean": "failure_rate", "sum": "failed", "count": "orders"}))
    rates["failure_rate_pct"] = (rates.failure_rate * 100).round(2)
    return {
        "test": "Chi-square test of independence",
        "question": "Does the chance an order fails (canceled/unavailable) depend on payment type?",
        "n_orders": int(n), "chi2": round(float(chi2), 2), "dof": int(dof),
        "p_value": float(p), "cramers_v": round(float(cramers_v), 4),
        "failure_rate_by_payment_type_pct": rates.failure_rate_pct.to_dict(),
        "orders_by_payment_type": rates.orders.astype(int).to_dict(),
    }


def interpret(r: dict, kind: str) -> str:
    sig = "statistically significant" if r["p_value"] < 0.05 else "NOT statistically significant"
    if kind == "review":
        return (f"Late deliveries average {r['mean_late']} stars vs {r['mean_on_time']} for on-time "
                f"orders (difference {r['mean_diff']}, 95% CI {r['mean_diff_ci95']}). The gap is {sig} "
                f"and very large: a random late order outscores a random on-time order only "
                f"{r['prob_late_scores_higher']*100:.1f}% of the time.")
    if kind == "repeat":
        return (f"Repeat rate is {r['repeat_rate_late_pct']}% after a late first order vs "
                f"{r['repeat_rate_on_time_pct']}% after an on-time one "
                f"(diff {r['diff_pct_points']} pts, 95% CI {r['diff_ci95_pct_points']}). The result is {sig}.")
    return (f"Failure rates differ by payment type (Chi2={r['chi2']}, p={r['p_value']:.3g}), a {sig} "
            f"result, but Cramer's V = {r['cramers_v']} means the association is "
            f"{'tiny' if r['cramers_v'] < 0.1 else 'modest'}.")


def main() -> None:
    df = load()
    results = {
        "review_vs_delay": test_review_vs_delay(df),
        "repeat_vs_delay": test_repeat_vs_delay(df),
        "payment_vs_failure": test_payment_vs_failure(df),
    }
    for key, kind in [("review_vs_delay", "review"), ("repeat_vs_delay", "repeat"),
                      ("payment_vs_failure", "payment")]:
        results[key]["takeaway"] = interpret(results[key], kind)
        print(f"\n--- {results[key]['test']} ---\n{results[key]['question']}")
        print(json.dumps({k: v for k, v in results[key].items() if k not in ('test', 'question')}, indent=2))
    EXPORT_DIR.mkdir(exist_ok=True)
    (EXPORT_DIR / "stats_results.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
