# Pipeline documentation

This file explains each step of the pipeline: the input, what the code does and the output.
The picture of the data flow is in `docs/data_flow_diagram.png`.

![Data flow](data_flow_diagram.png)

## Input data

| Source | Format | Content |
|--------|--------|---------|
| `data/input/customers.csv` | CSV | customer_id, first_name, last_name, email, phone, city, country, signup_date |
| `data/input/orders.json` | JSON | one record for every product in an order: order_id, customer_id, product_id, quantity, order_date, status |
| DummyJSON REST API (`https://dummyjson.com/products`) | JSON | id, title, price, category, rating of every product |

The two files are sample files with problems on purpose: duplicate rows, missing values and different formats.

## 1. Extract (`etl/extract.py`)

- `read_customers_csv()`, `read_orders_json()` read the two files.
- `get_products_from_api()` sends a GET request with the `requests` library. `raise_for_status()` raises an error
  if the status code is not 200, so the task fails and Airflow retries it.
- `run()` saves the raw data in `data/staging/raw_*.csv`.

## 2. Validate (`etl/validate.py`)

- The task **fails** if the data is empty or a required column is missing.
- Row problems (empty keys, duplicate rows, values that are not numbers) are only written in the log,
  because the Transform step cleans them.

## 3. Transform (`etl/transform.py`)

| Data | Cleaning rule |
|------|---------------|
| Text columns | extra spaces are removed, empty text becomes a missing value |
| Customers | rows without `customer_id` or `first_name` are removed; names are written like `Ahmed`; email in lower case; phone keeps only digits (`+20 100 123 4567` becomes `01001234567`); country spellings are unified (`EGYPT`, `eg` become `Egypt`); the same `customer_id` twice keeps the first row; missing email, phone, city or country becomes `Unknown` |
| Dates | `YYYY-MM-DD`, `DD/MM/YYYY` and `Mon DD, YYYY` all become `YYYY-MM-DD`; a missing order date removes the order row; a missing signup date stays empty |
| Orders | rows without a key, date or quantity are removed; quantity must be more than 0; status in lower case, a missing status becomes `unknown`; duplicate rows are removed |
| Products | `id` is renamed to `product_id`; price rounded to 2 digits; category written like `Mens Shirts` |
| `dim_date` | one row for every different order date (year, month, quarter, day name ...) |
| `fact_sales` | orders are joined with customers and products (orders of unknown customers or products are removed); `unit_price` is the product price and `total_amount = quantity x unit_price`; one row = one product inside one order (`order_id` + `product_id`); if the same pair comes twice with different values, Transform stops with an error |

The clean data is saved in `data/staging/clean_*.csv`.

## 4. Load (`etl/load.py`)

- `create_tables()`, `create_indexes()`, `create_views()` run the SQL files in `sql/` (they use `IF NOT EXISTS`,
  so they are safe to run again).
- `load_dimensions()` adds the rows with `INSERT OR IGNORE`, so a customer, product or date that already exists is skipped.
- `load_fact_sales()` adds only the orders whose `order_id` is not already in `fact_sales`
  (incremental, append-based loading). The `customer_id` and `product_id` are replaced by the keys of the dimensions.
- If something fails, the changes are rolled back.

## 5. Quality Check (`etl/quality_check.py`)

| Check | What it looks for |
|-------|-------------------|
| duplicates | repeated `customer_id`, `product_id`, or the same product twice in one order |
| missing values | empty values in the key columns of every table |
| row counts | every table has rows, and every row that Transform prepared is in `fact_sales` |
| foreign keys | rows of `fact_sales` that point to a customer, product or date that does not exist |

If a check finds a problem it is written in the log and the task fails.

## Logging and retry

- `etl/config.py` creates a logger for every step. The messages go to the screen (so they appear in the Airflow
  task log) and to `logs/pipeline.log`.
- In the DAG, `retries=3` and `retry_delay=30 seconds` for the tasks. Validate and Quality Check have `retries=0`.
