-- State-level revenue and delivery performance.
-- Compares revenue, average delivery time, late deliveries and reviews.
-- Includes states with at least 500 orders.

WITH state AS (
    SELECT customer_state,
           COUNT(*)                                     AS orders,
           SUM(net_revenue)                             AS net_revenue,
           AVG(CASE WHEN is_delivered = 1 THEN delivery_days END) AS avg_delivery_days,
           AVG(is_late)                                 AS late_rate,
           AVG(review_score)                            AS avg_review
    FROM fact_orders
    GROUP BY customer_state
    HAVING COUNT(*) >= 500
)
SELECT customer_state,
       orders,
       ROUND(net_revenue, 2)                                AS net_revenue,
       RANK() OVER (ORDER BY net_revenue DESC)              AS revenue_rank,
       ROUND(avg_delivery_days, 1)                          AS avg_delivery_days,
       ROUND(100.0 * late_rate, 2)                          AS late_delivery_pct,
       ROW_NUMBER() OVER (ORDER BY late_rate DESC)          AS lateness_rank,
       ROUND(avg_review, 2)                                 AS avg_review_score
FROM state
ORDER BY net_revenue DESC;
