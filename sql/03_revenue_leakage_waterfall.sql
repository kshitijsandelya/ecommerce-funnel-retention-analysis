-- Revenue leakage analysis.
-- Business question: How much order value failed to become delivered revenue?
-- Leakage categories are assigned during ETL:
-- Canceled, unavailable, and stuck in the order pipeline.

WITH by_bucket AS (
    SELECT leakage_bucket,
           COUNT(*)           AS orders,
           SUM(order_value)   AS order_value
    FROM fact_orders
    GROUP BY leakage_bucket
)
SELECT leakage_bucket,
       orders,
       ROUND(order_value, 2)                                              AS order_value,
       ROUND(100.0 * order_value / SUM(order_value) OVER (), 2)           AS pct_of_total_value,
       CASE WHEN leakage_bucket = 'None (delivered)' THEN NULL
            ELSE RANK() OVER (PARTITION BY (leakage_bucket <> 'None (delivered)')
                              ORDER BY order_value DESC) END              AS leakage_rank
FROM by_bucket
ORDER BY order_value DESC;
