-- Indexes on the fields that we search or join on often

CREATE INDEX IF NOT EXISTS idx_fact_customer_key ON fact_sales (customer_key);
CREATE INDEX IF NOT EXISTS idx_fact_product_key  ON fact_sales (product_key);
CREATE INDEX IF NOT EXISTS idx_fact_date_key     ON fact_sales (date_key);
CREATE INDEX IF NOT EXISTS idx_fact_order_id     ON fact_sales (order_id);

CREATE INDEX IF NOT EXISTS idx_dim_customer_id   ON dim_customer (customer_id);
CREATE INDEX IF NOT EXISTS idx_dim_product_id    ON dim_product (product_id);
