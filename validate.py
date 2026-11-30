"""Step 2 - Validate: check that the raw data has the right shape before we clean it.

If the structure is wrong (a column is missing or the data is empty) the task fails.
Small problems inside the rows (missing values, duplicates, bad numbers) are only written
in the log, because the Transform step cleans them.
"""
import pandas as pd

from etl import config

logger = config.get_logger("validate")


def check_structure(df, required_columns, name):
    """Fail if the data is empty or if a required column is missing."""
    if df.empty:
        raise ValueError(f"{name}: the data is empty")
    missing = [c for c in required_columns if c not in df.columns]
    if missing:
        raise ValueError(f"{name}: missing required columns {missing}")


def report_row_problems(df, key_columns, number_columns, name):
    """Write the row problems in the log (the Transform step fixes them)."""
    empty_keys = int(df[key_columns].isna().any(axis=1).sum())
    duplicates = int(df.duplicated().sum())
    bad_numbers = 0
    for col in number_columns:
        values = pd.to_numeric(df[col], errors="coerce")
        # a value that is not empty but cannot be a number is a bad number
        bad_numbers += int((values.isna() & df[col].notna()).sum())
    logger.info("%s: %s rows | %s rows with an empty key | %s duplicate rows | %s bad numbers",
                name, len(df), empty_keys, duplicates, bad_numbers)


def validate_customers(customers):
    check_structure(customers, ["customer_id", "first_name", "last_name", "email", "phone",
                                "city", "country", "signup_date"], "customers")
    report_row_problems(customers, ["customer_id", "first_name"], ["customer_id"], "customers")


def validate_orders(orders):
    check_structure(orders, ["order_id", "customer_id", "product_id", "quantity",
                             "order_date", "status"], "orders")
    report_row_problems(orders, ["order_id", "customer_id", "product_id", "order_date"],
                        ["order_id", "customer_id", "product_id", "quantity"], "orders")


def validate_products(products):
    check_structure(products, ["id", "title", "price", "category", "rating"], "products")
    report_row_problems(products, ["id", "title"], ["id", "price", "rating"], "products")


def run():
    """Run the Validate task on the raw files that the Extract task saved."""
    logger.info("Validate started")
    validate_customers(pd.read_csv(config.STAGING_DIR / "raw_customers.csv", dtype=str))
    validate_orders(pd.read_csv(config.STAGING_DIR / "raw_orders.csv", dtype=str))
    validate_products(pd.read_csv(config.STAGING_DIR / "raw_products.csv"))
    logger.info("Validate finished: the structure of all the data is correct")
