-- Impact of delivery delays on reviews and repeat purchases.
-- Repeat purchase is measured on first orders with a full 180-day
-- observation window.

WITH delivered AS (
    SELECT *,
           CASE WHEN delivery_delay_days <= 0  THEN '1. On time / early'
                WHEN delivery_delay_days <= 3  THEN '2. 1-3 days late'
                WHEN delivery_delay_days <= 7  THEN '3. 4-7 days late'
                ELSE                                '4. 8+ days late' END AS delay_bucket
    FROM fact_orders
    WHERE order_status = 'delivered'
      AND delivery_delay_days IS NOT NULL
)
SELECT delay_bucket,
       COUNT(*)                                                         AS orders,
       ROUND(AVG(review_score), 2)                                      AS avg_review_score,
       ROUND(100.0 * AVG(CASE WHEN review_score <= 2 THEN 1.0
                              WHEN review_score IS NOT NULL THEN 0.0 END), 2) AS pct_1_2_star,
       SUM(CASE WHEN order_seq = 1 AND purchase_date <= '2018-02-28' THEN 1 END) AS first_orders_eligible,
       ROUND(100.0 * AVG(CASE WHEN order_seq = 1 AND purchase_date <= '2018-02-28'
                              THEN repeat_180d END), 2)                 AS repeat_rate_180d_pct
FROM delivered
GROUP BY delay_bucket
ORDER BY delay_bucket;
