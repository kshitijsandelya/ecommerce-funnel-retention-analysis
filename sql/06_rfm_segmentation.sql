-- Customer segmentation using recency, frequency and monetary value.
-- Frequency uses fixed thresholds because most customers purchase only once.
-- Analysis reference date: 2018-08-31.

WITH customer AS (
    SELECT customer_unique_id,
           CAST(JULIANDAY('2018-08-31') - JULIANDAY(MAX(purchase_date)) AS INTEGER) AS recency_days,
           COUNT(*)            AS frequency,
           SUM(net_revenue)    AS monetary
    FROM fact_orders
    WHERE is_delivered = 1
    GROUP BY customer_unique_id
),
scored AS (
    SELECT *,
           6 - NTILE(5) OVER (ORDER BY recency_days ASC, customer_unique_id) AS r_score,
           CASE WHEN frequency >= 3 THEN 3 WHEN frequency = 2 THEN 2 ELSE 1 END AS f_score,
           NTILE(5) OVER (ORDER BY monetary ASC, customer_unique_id)         AS m_score
    FROM customer
),
segmented AS (
    SELECT *,
           CASE
             WHEN f_score >= 2                          THEN 'Loyal (repeat buyers)'
             WHEN r_score >= 4 AND m_score >= 4         THEN 'New big spenders'
             WHEN r_score >= 4                          THEN 'Recent one-time buyers'
             WHEN r_score <= 2 AND m_score >= 4         THEN 'At-risk high value'
             WHEN r_score <= 2                          THEN 'Lapsed one-time buyers'
             ELSE                                            'Mid-recency one-time buyers'
           END AS segment
    FROM scored
)
SELECT segment,
       COUNT(*)                                                AS customers,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)      AS pct_customers,
       ROUND(SUM(monetary), 2)                                 AS revenue,
       ROUND(100.0 * SUM(monetary) / SUM(SUM(monetary)) OVER (), 2) AS pct_revenue,
       ROUND(AVG(monetary), 2)                                 AS avg_revenue_per_customer,
       ROUND(AVG(recency_days), 0)                             AS avg_recency_days
FROM segmented
GROUP BY segment
ORDER BY revenue DESC;
