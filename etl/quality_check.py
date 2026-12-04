"""Step 5 - Quality Check: look at the data inside the database and make sure it is correct.

Every check returns a list of problems. An empty list means the check passed.
If any check finds a problem the task fails.
"""
import pandas as pd

from etl import config, load

logger = config.get_logger("quality_check")


def count(conn, sql):
    return conn.execute(sql).fetchone()[0]


def check_duplicates(conn):
    problems = []
    queries = {
        "dim_customer has duplicate customer_id":
            "SELECT COUNT(*) FROM (SELECT customer_id FROM dim_customer GROUP BY customer_id HAVING COUNT(*) > 1)",
        "dim_product has duplicate product_id":
            "SELECT COUNT(*) FROM (SELECT product_id FROM dim_product GROUP BY product_id HAVING COUNT(*) > 1)",
        "fact_sales has the same product twice in an order":
            "SELECT COUNT(*) FROM (SELECT order_id, product_key FROM fact_sales GROUP BY order_id, product_key HAVING COUNT(*) > 1)",
    }
    for message, sql in queries.items():
        found = count(conn, sql)
        if found > 0:
            problems.append(f"{message}: {found}")
    return problems


def check_missing_values(conn):
    problems = []
    key_columns = {
        "dim_customer": ["customer_id", "first_name", "last_name", "email", "phone", "city", "country"],
        "dim_product": ["product_id", "title", "category", "price"],
        "dim_date": ["date_key", "full_date"],
        "fact_sales": ["order_id", "customer_key", "product_key", "date_key", "quantity",
                       "unit_price", "total_amount", "order_status"],
    }
    for table, columns in key_columns.items():
        for col in columns:
            found = count(conn, f"SELECT COUNT(*) FROM {table} WHERE {col} IS NULL")
            if found > 0:
                problems.append(f"{table}.{col} has {found} missing values")
    return problems


def check_row_counts(conn):
    problems = []
    for table in ["dim_customer", "dim_product", "dim_date", "fact_sales"]:
        if count(conn, f"SELECT COUNT(*) FROM {table}") == 0:
            problems.append(f"{table} is empty")

    # every row that the Transform task prepared must be in fact_sales
    prepared = pd.read_csv(config.STAGING_DIR / "clean_fact_sales.csv")
    ids = ",".join(str(i) for i in prepared["order_id"].unique())
    in_database = count(conn, f"SELECT COUNT(*) FROM fact_sales WHERE order_id IN ({ids})")
    if in_database != len(prepared):
        problems.append(f"fact_sales has {in_database} rows for the new orders, expected {len(prepared)}")
    return problems


def check_foreign_keys(conn):
    problems = []
    queries = {
        "fact_sales rows without a customer":
            "SELECT COUNT(*) FROM fact_sales f LEFT JOIN dim_customer c ON f.customer_key = c.customer_key WHERE c.customer_key IS NULL",
        "fact_sales rows without a product":
            "SELECT COUNT(*) FROM fact_sales f LEFT JOIN dim_product p ON f.product_key = p.product_key WHERE p.product_key IS NULL",
        "fact_sales rows without a date":
            "SELECT COUNT(*) FROM fact_sales f LEFT JOIN dim_date d ON f.date_key = d.date_key WHERE d.date_key IS NULL",
    }
    for message, sql in queries.items():
        found = count(conn, sql)
        if found > 0:
            problems.append(f"{message}: {found}")
    return problems


def run():
    """Run the Quality Check task on the database."""
    logger.info("Quality Check started")
    conn = load.connect()
    try:
        checks = [("duplicates", check_duplicates), ("missing values", check_missing_values),
                  ("row counts", check_row_counts), ("foreign keys", check_foreign_keys)]
        all_problems = []
        for name, check in checks:
            problems = check(conn)
            if problems:
                logger.error("Check %s FAILED: %s", name, "; ".join(problems))
                all_problems += problems
            else:
                logger.info("Check %s PASSED", name)
    finally:
        conn.close()

    if all_problems:
        raise ValueError("Quality Check failed: " + "; ".join(all_problems))
    logger.info("Quality Check finished: all checks passed")
