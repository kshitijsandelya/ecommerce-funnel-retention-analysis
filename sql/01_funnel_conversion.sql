-- Order lifecycle funnel and stage-by-stage drop-off.
-- Business question: Where do orders get lost between placement and delivery?
-- Olist has no browsing or cart data, so the funnel starts at order placement.

WITH stages AS (
    SELECT 1 AS stage_no, 'Placed'    AS stage, SUM(f_placed)    AS orders FROM fact_orders
    UNION ALL
    SELECT 2, 'Approved',  SUM(f_approved)  FROM fact_orders
    UNION ALL
    SELECT 3, 'Shipped',   SUM(f_shipped)   FROM fact_orders
    UNION ALL
    SELECT 4, 'Delivered', SUM(f_delivered) FROM fact_orders
    UNION ALL
    SELECT 5, 'Reviewed',  SUM(f_reviewed)  FROM fact_orders
)
SELECT
    stage_no,
    stage,
    orders,
    ROUND(100.0 * orders / FIRST_VALUE(orders) OVER (ORDER BY stage_no), 2) AS pct_of_placed,
    LAG(orders) OVER (ORDER BY stage_no) - orders                           AS orders_lost,
    ROUND(100.0 * (LAG(orders) OVER (ORDER BY stage_no) - orders)
          / LAG(orders) OVER (ORDER BY stage_no), 2)                        AS drop_off_pct
FROM stages
ORDER BY stage_no;
