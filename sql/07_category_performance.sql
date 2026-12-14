-- Product category performance.
-- Compares category revenue, delivery delays and customer reviews.
-- Revenue includes item prices from delivered orders, excluding freight.

WITH cat AS (
    SELECT p.category,
           COUNT(DISTINCT i.order_id)                      AS orders,
           SUM(i.price)                                    AS revenue,
           AVG(o.is_late)                                  AS late_rate,
           AVG(o.review_score)                             AS avg_review
    FROM fact_order_items i
    JOIN fact_orders   o ON o.order_id   = i.order_id
    JOIN dim_products  p ON p.product_id = i.product_id
    WHERE o.order_status = 'delivered'
    GROUP BY p.category
)
SELECT RANK() OVER (ORDER BY revenue DESC)                                   AS revenue_rank,
       category,
       orders,
       ROUND(revenue, 2)                                                     AS revenue,
       ROUND(100.0 * revenue / SUM(revenue) OVER (), 2)                      AS pct_of_revenue,
       ROUND(100.0 * SUM(revenue) OVER (ORDER BY revenue DESC
                                        ROWS UNBOUNDED PRECEDING)
             / SUM(revenue) OVER (), 2)                                      AS cumulative_pct,
       ROUND(100.0 * late_rate, 2)                                           AS late_delivery_pct,
       ROUND(avg_review, 2)                                                  AS avg_review_score
FROM cat
WHERE orders >= 100          -- Exclude categories with fewer than 100 orders
ORDER BY revenue DESC
LIMIT 20;
