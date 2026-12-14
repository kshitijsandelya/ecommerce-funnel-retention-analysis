# Metrics Glossary

Precise definitions so every number in the project (SQL, notebook, Streamlit, Power BI) means the same thing. Being able to define a metric precisely is a core analyst skill — interviewers love asking "how did you define churn / repeat?".

| Metric | Definition | Where |
|---|---|---|
| **Orders** | Count of orders placed in the window (Jan 2017 – Aug 2018). | `COUNT(*)` on `fact_orders` |
| **GMV** (Gross Merchandise Value) | Sum of `order_value` for **all** orders, delivered or not. `order_value` = item prices + freight (payment amount if the order has no items). | `SUM(order_value)` |
| **Net revenue** | Sum of `order_value` for **delivered** orders only — money actually realised. | `SUM(net_revenue)` |
| **Average order value (AOV)** | GMV ÷ orders. | |
| **Delivery conversion** | Orders with a delivery timestamp ÷ orders placed. | `AVG(f_delivered)` |
| **Funnel stages** | Placed → Approved (has approval time) → Shipped (handed to carrier) → Delivered (has delivery time) → Delivered & reviewed. Olist has no browsing/cart data, so "view → cart → checkout" cannot be measured. | `f_*` flags |
| **Late delivery** | Delivered **after** the estimated delivery date (`delivery_delay_days > 0`). Undelivered orders are excluded from the rate. | `is_late` |
| **Revenue leakage** | `order_value` of orders that never became delivered revenue: **Canceled**, **Unavailable** (out of stock), **Stuck in pipeline** (shipped / invoiced / processing / created / approved but never delivered as of the data snapshot). | `leaked_value` |
| **Leakage %** | Leaked value ÷ GMV. | |
| **At-risk revenue** | `order_value` of orders delivered late **and** reviewed 1-2★. This is *not* lost revenue, it is revenue from customers likely to churn or complain, so it is reported separately and **not** added to leakage. | `at_risk_value` |
| **Customer** | A person = `customer_unique_id`. Never `customer_id`. | |
| **Repeat customer rate** | Customers with 2+ orders ÷ all customers (within the filtered data). | dashboard KPI |
| **Cohort** | All customers whose first-ever order was in the same calendar month. | `cohort_month` |
| **Cohort retention (month k)** | Customers from the cohort who placed **any** order in month *cohort + k* ÷ cohort size. Month 0 is 100% by definition. Cells that fall after Aug 2018 are blank (not 0%). | SQL 02 |
| **180-day repeat rate** | Of customers' **first** orders placed on or before 28 Feb 2018 (so a full 180-day follow-up exists), the share where the customer ordered again within 180 days. | `repeat_180d`, SQL 05, stats test 2 |
| **Recency / Frequency / Monetary** | Days since last purchase as of 31 Aug 2018 / number of delivered orders / total delivered revenue. | SQL 06 |
| **RFM scoring** | Recency and Monetary: quintiles (`NTILE(5)`). Frequency: fixed 1 / 2 / 3+ rule because ~97% of customers have exactly one order (quintiles would be meaningless). | SQL 06 |
| **Delay buckets** | On time/early (≤0 days), 1-3, 4-7, 8+ days late. | SQL 05 |

## Statistical terms used

| Term | Plain English |
|---|---|
| **p-value** | If there were truly no difference, how likely would we be to see a gap at least this large by luck? Small (< 0.05) = unlikely to be luck. It does **not** measure how big or important the effect is. |
| **Confidence interval (95%)** | A range that would contain the true value in about 95 of 100 repeated studies. If a CI for a difference includes 0, the effect is not statistically significant. |
| **Effect size** | How big the difference is. Used because with ~100k rows, even tiny differences are "significant". Here: rank-biserial correlation (Mann-Whitney) and Cramér's V (chi-square). |
| **Statistical power** | The test's ability to detect a real effect. Rare outcomes (3% repeat rate) give low power — a key reason the repeat-purchase test is inconclusive. |
