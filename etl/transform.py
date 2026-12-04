"""Step 3 - Transform: clean the data with Pandas and prepare the star schema tables."""
from datetime import datetime

import pandas as pd

from etl import config

logger = config.get_logger("transform")

# the date formats that we find in the input files
DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%b %d, %Y"]

# different spellings of the same country
COUNTRY_NAMES = {"eg": "Egypt", "egypt": "Egypt"}


def clean_date(text):
    """Return the date as YYYY-MM-DD, or None if the text is empty or not a date."""
    if pd.isna(text):
        return None
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(str(text).strip(), date_format).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def clean_phone(text):
    """Keep only the digits. A number that starts with 20 (the country code) starts with 0 instead."""
    if pd.isna(text):
        return None
    digits = "".join(ch for ch in str(text) if ch.isdigit())
    if digits.startswith("20") and len(digits) == 12:
        digits = "0" + digits[2:]
    return digits or None


def clean_country(text):
    if pd.isna(text):
        return None
    name = str(text).strip()
    return COUNTRY_NAMES.get(name.lower(), name.title())


def strip_text(df):
    """Remove the extra spaces and turn empty text into missing values."""
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].str.strip().replace("", pd.NA)
    return df


def clean_customers(customers):
    df = strip_text(customers.copy())
    start = len(df)

    df["customer_id"] = pd.to_numeric(df["customer_id"], errors="coerce")
    df = df.dropna(subset=["customer_id", "first_name"])
    df["customer_id"] = df["customer_id"].astype(int)

    df["first_name"] = df["first_name"].str.title()
    df["last_name"] = df["last_name"].str.title()
    df["email"] = df["email"].str.lower()
    df["phone"] = df["phone"].apply(clean_phone)
    df["city"] = df["city"].str.title()
    df["country"] = df["country"].apply(clean_country)
    df["signup_date"] = df["signup_date"].apply(clean_date)

    # the same customer written twice: keep the first one
    df = df.drop_duplicates(subset="customer_id")

    # missing text becomes "Unknown" (a missing signup_date stays empty)
    for col in ["last_name", "email", "phone", "city", "country"]:
        df[col] = df[col].fillna("Unknown")

    logger.info("Customers cleaned: %s rows in, %s rows out", start, len(df))
    return df.reset_index(drop=True)


def clean_orders(orders):
    df = strip_text(orders.copy())
    start = len(df)

    for col in ["order_id", "customer_id", "product_id", "quantity"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["order_date"] = df["order_date"].apply(clean_date)

    # a row without a key, a date or a quantity cannot be used
    df = df.dropna(subset=["order_id", "customer_id", "product_id", "quantity", "order_date"])
    for col in ["order_id", "customer_id", "product_id", "quantity"]:
        df[col] = df[col].astype(int)
    df = df[df["quantity"] > 0]

    df["status"] = df["status"].str.lower().fillna("unknown")

    # the same order line written twice: keep the first one
    df = df.drop_duplicates()

    logger.info("Orders cleaned: %s rows in, %s rows out", start, len(df))
    return df.reset_index(drop=True)


def clean_products(products):
    df = strip_text(products.copy())
    start = len(df)

    df = df.rename(columns={"id": "product_id"})
    df["product_id"] = pd.to_numeric(df["product_id"], errors="coerce")
    df["price"] = pd.to_numeric(df["price"], errors="coerce").round(2)
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    df = df.dropna(subset=["product_id", "title", "price"])
    df["product_id"] = df["product_id"].astype(int)

    df["category"] = df["category"].fillna("unknown").str.replace("-", " ").str.title()
    df = df.drop_duplicates(subset="product_id")

    logger.info("Products cleaned: %s rows in, %s rows out", start, len(df))
    return df[["product_id", "title", "category", "price", "rating"]].reset_index(drop=True)


def build_dim_date(order_dates):
    """Make one row for every different date that appears in the orders."""
    dates = pd.to_datetime(pd.Series(order_dates).drop_duplicates())
    dim = pd.DataFrame({"full_date": dates.dt.strftime("%Y-%m-%d")})
    dim["date_key"] = dates.dt.strftime("%Y%m%d").astype(int)
    dim["day"] = dates.dt.day
    dim["month"] = dates.dt.month
    dim["month_name"] = dates.dt.strftime("%B")
    dim["quarter"] = dates.dt.quarter
    dim["year"] = dates.dt.year
    dim["day_of_week"] = dates.dt.strftime("%A")
    dim = dim[["date_key", "full_date", "day", "month", "month_name", "quarter", "year", "day_of_week"]]
    return dim.sort_values("date_key").reset_index(drop=True)


def build_fact_sales(orders, customers, products):
    """Join the orders with the customers and the products to make the rows of fact_sales."""
    start = len(orders)

    # keep only the orders of customers and products that we know
    df = orders.merge(customers[["customer_id"]], on="customer_id", how="inner")
    df = df.merge(products[["product_id", "price"]], on="product_id", how="inner")
    logger.info("Orders of unknown customers or products removed: %s rows", start - len(df))

    df["date_key"] = df["order_date"].str.replace("-", "").astype(int)
    df["unit_price"] = df["price"]
    df["total_amount"] = (df["quantity"] * df["unit_price"]).round(2)
    df = df.rename(columns={"status": "order_status"})

    # one row of fact_sales = one product inside one order (order_id + product_id).
    # Rows that are exactly the same were already removed in clean_orders.
    # If the same pair is still here, the two rows have different values,
    # so we stop and show the problem instead of deleting one of them.
    same_line = df.duplicated(subset=["order_id", "product_id"], keep=False)
    if same_line.any():
        bad = df.loc[same_line, ["order_id", "product_id"]].drop_duplicates()
        raise ValueError(f"Same product twice in one order with different values: {len(bad)} case(s), "
                         f"first order_id = {bad.iloc[0]['order_id']}")

    df = df[["order_id", "customer_id", "product_id", "date_key", "quantity",
             "unit_price", "total_amount", "order_status"]]
    logger.info("fact_sales rows prepared: %s", len(df))
    return df.reset_index(drop=True)


def run():
    """Run the Transform task on the raw files and save the clean files in the staging folder."""
    logger.info("Transform started")
    customers = clean_customers(pd.read_csv(config.STAGING_DIR / "raw_customers.csv", dtype=str))
    orders = clean_orders(pd.read_csv(config.STAGING_DIR / "raw_orders.csv", dtype=str))
    products = clean_products(pd.read_csv(config.STAGING_DIR / "raw_products.csv"))
    dim_date = build_dim_date(orders["order_date"])
    fact_sales = build_fact_sales(orders, customers, products)

    customers.to_csv(config.STAGING_DIR / "clean_customers.csv", index=False)
    products.to_csv(config.STAGING_DIR / "clean_products.csv", index=False)
    dim_date.to_csv(config.STAGING_DIR / "clean_dim_date.csv", index=False)
    fact_sales.to_csv(config.STAGING_DIR / "clean_fact_sales.csv", index=False)
    logger.info("Transform finished")
