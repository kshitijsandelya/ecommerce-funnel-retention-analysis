-- Monthly customer cohort retention.
-- Customers are identified using customer_unique_id because customer_id
-- can change between orders.
-- Only periods covered by the dataset are included in retention calculations.

WITH cohort_size AS (
    SELECT cohort_month,
           COUNT(DISTINCT customer_unique_id) AS cohort_customers
    FROM fact_orders
    WHERE order_seq = 1
      AND cohort_month >= '2017-01-01'
    GROUP BY cohort_month
),
activity AS (
    SELECT cohort_month,
           months_since_cohort,
           COUNT(DISTINCT customer_unique_id) AS active_customers
    FROM fact_orders
    WHERE cohort_month >= '2017-01-01'
      AND months_since_cohort BETWEEN 0 AND 6
    GROUP BY cohort_month, months_since_cohort
),
grid AS (   
    SELECT c.cohort_month, c.cohort_customers, m.k AS months_since_cohort
    FROM cohort_size c
    CROSS JOIN (SELECT 0 AS k UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL
                SELECT 3 UNION ALL SELECT 4 UNION ALL SELECT 5 UNION ALL SELECT 6) m
)
SELECT SUBSTR(g.cohort_month, 1, 7)                       AS cohort,
       g.cohort_customers,
       g.months_since_cohort,
       COALESCE(a.active_customers, 0)                    AS active_customers,
       ROUND(100.0 * COALESCE(a.active_customers, 0) / g.cohort_customers, 2) AS retention_pct
FROM grid g
LEFT JOIN activity a
       ON a.cohort_month = g.cohort_month
      AND a.months_since_cohort = g.months_since_cohort
WHERE DATE(g.cohort_month, '+' || g.months_since_cohort || ' months') <= '2018-08-01'
ORDER BY g.cohort_month, g.months_since_cohort;
