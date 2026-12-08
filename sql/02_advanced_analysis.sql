-- Northwind Sales Analytics: advanced analysis on the STAR-SCHEMA WAREHOUSE
-- Database: data/warehouse/northwind_dw.db (built by etl/extract_transform_load.py)
-- Scope: 2020-01-01 to 2022-12-31. Revenue = unit_price * quantity * (1 - discount)
-- Each query starts with "-- name: <id>" so the notebook can load it by name.


-- name: a1_yearly_kpis
-- A1 – Yearly KPIs with year-over-year change (window function LAG)
WITH yearly AS (
    SELECT d.year,
           COUNT(DISTINCT f.order_id)     AS orders,
           COUNT(DISTINCT f.customer_key) AS customers,
           SUM(f.revenue)                 AS revenue
    FROM fact_sales f
    JOIN dim_date d ON d.date_key = f.order_date_key
    GROUP BY d.year
)
SELECT year,
       orders,
       customers,
       ROUND(revenue, 0)                                                   AS revenue,
       ROUND(revenue / orders, 0)                                          AS avg_order_value,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY year))
             / LAG(revenue) OVER (ORDER BY year), 1)                       AS revenue_yoy_pct
FROM yearly
ORDER BY year;


-- name: a2_product_abc
-- A2 – ABC / Pareto classification of products
-- A = products that together make the first 50 % of revenue, B = up to 80 %, C = the rest
WITH product_revenue AS (
    SELECT p.product_name, p.category, p.discontinued, SUM(f.revenue) AS revenue
    FROM fact_sales f
    JOIN dim_product p ON p.product_key = f.product_key
    GROUP BY p.product_key
),
ranked AS (
    SELECT *,
           ROW_NUMBER() OVER (ORDER BY revenue DESC)                       AS revenue_rank,
           100.0 * revenue / SUM(revenue) OVER ()                          AS share_pct,
           100.0 * SUM(revenue) OVER (ORDER BY revenue DESC
                                      ROWS UNBOUNDED PRECEDING)
                 / SUM(revenue) OVER ()                                    AS cumulative_pct
    FROM product_revenue
)
SELECT revenue_rank, product_name, category, discontinued,
       ROUND(revenue, 0)        AS revenue,
       ROUND(share_pct, 2)      AS share_pct,
       ROUND(cumulative_pct, 1) AS cumulative_pct,
       CASE WHEN cumulative_pct - share_pct < 50 THEN 'A'
            WHEN cumulative_pct - share_pct < 80 THEN 'B'
            ELSE 'C' END        AS abc_class
FROM ranked
ORDER BY revenue_rank;


-- name: a3_customer_rfm
-- A3 – RFM customer segmentation (Recency, Frequency, Monetary)
-- Each customer gets a score 1–4 per dimension with NTILE (4 = best), then a segment name.
WITH customer_stats AS (
    SELECT c.customer_name, c.country,
           MAX(o.order_date_key)                        AS last_order_key,
           COUNT(*)                                     AS frequency,
           SUM(s.order_revenue)                         AS monetary
    FROM fact_orders o
    JOIN dim_customer c ON c.customer_key = o.customer_key
    JOIN (SELECT order_id, SUM(revenue) AS order_revenue
          FROM fact_sales GROUP BY order_id) s ON s.order_id = o.order_id
    GROUP BY c.customer_key
),
scored AS (
    SELECT *,
           CAST(julianday('2022-12-31') - julianday(substr(last_order_key, 1, 4) || '-' ||
                substr(last_order_key, 5, 2) || '-' || substr(last_order_key, 7, 2)) AS INTEGER)
                                                    AS recency_days,
           NTILE(4) OVER (ORDER BY last_order_key ASC) AS r_score,
           NTILE(4) OVER (ORDER BY frequency ASC)      AS f_score,
           NTILE(4) OVER (ORDER BY monetary ASC)       AS m_score
    FROM customer_stats
)
SELECT customer_name, country, recency_days, frequency,
       ROUND(monetary, 0) AS monetary,
       r_score, f_score, m_score,
       CASE WHEN f_score >= 3 AND m_score >= 3 AND r_score >= 3 THEN 'Champions'
            WHEN f_score >= 3 AND m_score >= 3                 THEN 'Loyal – check in'
            WHEN m_score >= 3                                  THEN 'Big spenders'
            WHEN r_score >= 3                                  THEN 'Recent, low value'
            ELSE 'Needs attention' END AS segment
FROM scored
ORDER BY monetary DESC;


-- name: a4_late_by_delivery_window
-- A4 – Root cause of late deliveries: the promised delivery window
-- promised_days = days between the order date and the date promised to the customer (required date)
SELECT promised_window,
       COUNT(*)                          AS orders,
       SUM(is_late)                      AS late_orders,
       ROUND(100.0 * AVG(is_late), 1)    AS late_pct,
       ROUND(AVG(days_to_ship), 1)       AS avg_days_to_ship
FROM fact_orders
GROUP BY promised_window, promised_window_sort
ORDER BY promised_window_sort;


-- name: a5_late_by_shipper
-- A5 – Shipping performance per carrier (compare with A4: the carrier is NOT the main driver)
SELECT s.shipper_name,
       COUNT(*)                                             AS orders,
       ROUND(AVG(o.days_to_ship), 2)                        AS avg_days_to_ship,
       ROUND(100.0 * AVG(CASE WHEN o.days_to_ship <= 7 THEN 1 ELSE 0 END), 1) AS shipped_within_7_days_pct,
       ROUND(100.0 * AVG(o.is_late), 1)                     AS late_pct,
       ROUND(AVG(o.freight), 2)                             AS avg_freight
FROM fact_orders o
JOIN dim_shipper s ON s.shipper_key = o.shipper_key
GROUP BY s.shipper_name
ORDER BY late_pct DESC;


-- name: a6_discontinued_still_selling
-- A6 – Master-data check: products flagged as discontinued that still sell
SELECT p.product_name,
       p.category,
       ROUND(SUM(f.revenue), 0)                                     AS revenue,
       ROUND(100.0 * SUM(f.revenue) / (SELECT SUM(revenue) FROM fact_sales), 1) AS share_of_total_pct,
       MAX(d.date)                                                  AS last_sold_on
FROM fact_sales f
JOIN dim_product p ON p.product_key = f.product_key
JOIN dim_date d    ON d.date_key = f.order_date_key
WHERE p.discontinued = 1
GROUP BY p.product_key
ORDER BY revenue DESC;


-- name: a7_seasonality
-- A7 – Seasonality: average revenue per calendar month over the three years
WITH monthly AS (
    SELECT d.year, d.month_number, d.month_name, SUM(f.revenue) AS revenue
    FROM fact_sales f
    JOIN dim_date d ON d.date_key = f.order_date_key
    GROUP BY d.year, d.month_number
)
SELECT month_number, month_name,
       ROUND(AVG(revenue), 0)                                            AS avg_revenue,
       ROUND(100.0 * (AVG(revenue) / (SELECT AVG(revenue) FROM monthly) - 1), 1) AS vs_average_pct
FROM monthly
GROUP BY month_number
ORDER BY month_number;


-- name: a8_customer_concentration
-- A8 – How dependent is the company on its biggest customers?
WITH customer_revenue AS (
    SELECT customer_key, SUM(revenue) AS revenue FROM fact_sales GROUP BY customer_key
),
ranked AS (
    SELECT ROW_NUMBER() OVER (ORDER BY revenue DESC) AS customer_rank,
           COUNT(*) OVER ()                          AS customers,
           100.0 * SUM(revenue) OVER (ORDER BY revenue DESC ROWS UNBOUNDED PRECEDING)
                 / SUM(revenue) OVER ()              AS cumulative_pct
    FROM customer_revenue
)
SELECT 'Top 10 customers'                 AS customer_group,
       ROUND(MAX(cumulative_pct), 1)      AS share_of_revenue_pct
FROM ranked WHERE customer_rank <= 10
UNION ALL
SELECT 'Top 20 % of customers', ROUND(MAX(cumulative_pct), 1)
FROM ranked WHERE customer_rank <= ROUND(customers * 0.2);
