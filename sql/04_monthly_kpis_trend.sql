-- Monthly order, revenue and leakage trends.
-- Tracks month-over-month GMV growth and cumulative net revenue.

WITH monthly AS (
    SELECT SUBSTR(order_month, 1, 7)              AS month,
           COUNT(*)                               AS orders,
           COUNT(DISTINCT customer_unique_id)     AS customers,
           SUM(order_value)                       AS gmv,
           SUM(net_revenue)                       AS net_revenue,
           SUM(leaked_value)                      AS leaked_value,
           SUM(CASE WHEN is_delivered = 1 THEN 1 END) AS delivered_orders
    FROM fact_orders
    GROUP BY SUBSTR(order_month, 1, 7)
)
SELECT month,
       orders,
       customers,
       ROUND(gmv, 2)                                                        AS gmv,
       ROUND(net_revenue, 2)                                                AS net_revenue,
       ROUND(gmv / orders, 2)                                               AS avg_order_value,
       ROUND(100.0 * leaked_value / gmv, 2)                                 AS leakage_pct,
       ROUND(100.0 * (gmv - LAG(gmv) OVER (ORDER BY month))
             / LAG(gmv) OVER (ORDER BY month), 2)                           AS gmv_mom_growth_pct,
       ROUND(SUM(net_revenue) OVER (ORDER BY month), 2)                     AS cumulative_net_revenue
FROM monthly
ORDER BY month;
