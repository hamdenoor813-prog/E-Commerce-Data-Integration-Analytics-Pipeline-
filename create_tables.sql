-- Star schema of the e-commerce database (SQLite)

CREATE TABLE IF NOT EXISTS dim_customer (
    customer_key INTEGER PRIMARY KEY,            -- auto number
    customer_id  INTEGER NOT NULL UNIQUE,        -- id from the customers file
    first_name   TEXT,
    last_name    TEXT,
    email        TEXT,
    phone        TEXT,
    city         TEXT,
    country      TEXT,
    signup_date  TEXT                            -- YYYY-MM-DD
);

CREATE TABLE IF NOT EXISTS dim_product (
    product_key  INTEGER PRIMARY KEY,            -- auto number
    product_id   INTEGER NOT NULL UNIQUE,        -- id from the API
    title        TEXT,
    category     TEXT,
    price        REAL,
    rating       REAL
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_key     INTEGER PRIMARY KEY,            -- YYYYMMDD, for example 20260115
    full_date    TEXT NOT NULL,                  -- YYYY-MM-DD
    day          INTEGER,
    month        INTEGER,
    month_name   TEXT,
    quarter      INTEGER,
    year         INTEGER,
    day_of_week  TEXT
);

CREATE TABLE IF NOT EXISTS fact_sales (
    sales_key    INTEGER PRIMARY KEY,            -- auto number
    order_id     INTEGER NOT NULL,
    customer_key INTEGER NOT NULL REFERENCES dim_customer (customer_key),
    product_key  INTEGER NOT NULL REFERENCES dim_product (product_key),
    date_key     INTEGER NOT NULL REFERENCES dim_date (date_key),
    quantity     INTEGER,
    unit_price   REAL,
    total_amount REAL,                           -- quantity x unit_price
    order_status TEXT
);
