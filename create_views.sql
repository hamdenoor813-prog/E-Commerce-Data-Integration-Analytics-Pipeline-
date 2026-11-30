-- Views for the common analysis questions.
-- Cancelled orders are not counted as sales.

-- How much did each product category sell?
CREATE VIEW IF NOT EXISTS v_sales_by_category AS
SELECT p.category,
       SUM(f.quantity)                AS total_quantity,
       ROUND(SUM(f.total_amount), 2)  AS total_sales
FROM fact_sales f
JOIN dim_product p ON f.product_key = p.product_key
WHERE f.order_status <> 'cancelled'
GROUP BY p.category
ORDER BY total_sales DESC;

-- What are the total sales in each month?
CREATE VIEW IF NOT EXISTS v_sales_by_month AS
SELECT d.year,
       d.month,
       d.month_name,
       COUNT(DISTINCT f.order_id)     AS total_orders,
       ROUND(SUM(f.total_amount), 2)  AS total_sales
FROM fact_sales f
JOIN dim_date d ON f.date_key = d.date_key
WHERE f.order_status <> 'cancelled'
GROUP BY d.year, d.month, d.month_name
ORDER BY d.year, d.month;

-- Who are the 10 customers who spent the most?
CREATE VIEW IF NOT EXISTS v_top_customers AS
SELECT c.customer_id,
       c.first_name || ' ' || c.last_name AS customer_name,
       COUNT(DISTINCT f.order_id)         AS total_orders,
       ROUND(SUM(f.total_amount), 2)      AS total_spent
FROM fact_sales f
JOIN dim_customer c ON f.customer_key = c.customer_key
WHERE f.order_status <> 'cancelled'
GROUP BY c.customer_key, c.customer_id, customer_name
ORDER BY total_spent DESC
LIMIT 10;
