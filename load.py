"""Step 4 - Load: create the database and add the new rows to the star schema tables."""
import sqlite3

import pandas as pd

from etl import config

logger = config.get_logger("load")


def connect():
    """Open the SQLite database (the file is created if it does not exist)."""
    config.make_folders()
    conn = sqlite3.connect(config.DB_FILE)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def run_sql_file(conn, file_name):
    with open(config.SQL_DIR / file_name, encoding="utf-8") as f:
        conn.executescript(f.read())


def create_tables(conn):
    run_sql_file(conn, "create_tables.sql")
    logger.info("Tables are ready")


def create_indexes(conn):
    run_sql_file(conn, "create_indexes.sql")
    logger.info("Indexes are ready")


def create_views(conn):
    run_sql_file(conn, "create_views.sql")
    logger.info("Views are ready")


def insert_new_rows(conn, df, table):
    """Insert the rows of the DataFrame. A row that already exists (same id) is skipped.

    Returns the number of rows that were really added.
    """
    columns = list(df.columns)
    sql = f"INSERT OR IGNORE INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})"
    rows = df.astype(object).where(df.notna(), None).values.tolist()
    before = conn.total_changes
    conn.executemany(sql, rows)
    return conn.total_changes - before


def load_dimensions(conn, customers, products, dim_date):
    added = insert_new_rows(conn, customers, "dim_customer")
    logger.info("dim_customer: %s new rows", added)
    added = insert_new_rows(conn, products, "dim_product")
    logger.info("dim_product: %s new rows", added)
    added = insert_new_rows(conn, dim_date, "dim_date")
    logger.info("dim_date: %s new rows", added)


def load_fact_sales(conn, fact_sales):
    """Add only the orders that are not in fact_sales yet (incremental loading)."""
    old_orders = pd.read_sql("SELECT DISTINCT order_id FROM fact_sales", conn)["order_id"]
    new_rows = fact_sales[~fact_sales["order_id"].isin(old_orders)]

    # replace customer_id and product_id with the keys of the dimension tables
    customer_keys = pd.read_sql("SELECT customer_key, customer_id FROM dim_customer", conn)
    product_keys = pd.read_sql("SELECT product_key, product_id FROM dim_product", conn)
    new_rows = new_rows.merge(customer_keys, on="customer_id").merge(product_keys, on="product_id")

    new_rows = new_rows[["order_id", "customer_key", "product_key", "date_key", "quantity",
                         "unit_price", "total_amount", "order_status"]]
    new_rows.to_sql("fact_sales", conn, if_exists="append", index=False)
    logger.info("fact_sales: %s new rows (%s rows were already loaded)",
                len(new_rows), len(fact_sales) - len(new_rows))


def run():
    """Run the Load task: read the clean files and load them into the database."""
    logger.info("Load started")
    # phone is read as text so that the leading 0 is not lost
    customers = pd.read_csv(config.STAGING_DIR / "clean_customers.csv", dtype={"phone": str})
    products = pd.read_csv(config.STAGING_DIR / "clean_products.csv")
    dim_date = pd.read_csv(config.STAGING_DIR / "clean_dim_date.csv")
    fact_sales = pd.read_csv(config.STAGING_DIR / "clean_fact_sales.csv")

    conn = connect()
    try:
        create_tables(conn)
        create_indexes(conn)
        create_views(conn)
        load_dimensions(conn, customers, products, dim_date)
        load_fact_sales(conn, fact_sales)
        conn.commit()
    except Exception:
        conn.rollback()
        logger.exception("Load failed, the changes were rolled back")
        raise
    finally:
        conn.close()
    logger.info("Load finished")
