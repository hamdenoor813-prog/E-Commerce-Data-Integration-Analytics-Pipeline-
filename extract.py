"""Step 1 - Extract: read the customers file, the orders file and get the products from the API."""
import json

import pandas as pd
import requests

from etl import config

logger = config.get_logger("extract")


def read_customers_csv(path=config.CUSTOMERS_FILE):
    """Read the customers CSV file into a DataFrame."""
    customers = pd.read_csv(path, dtype=str)
    logger.info("Read %s customer rows from %s", len(customers), path)
    return customers


def read_orders_json(path=config.ORDERS_FILE):
    """Read the orders JSON file into a DataFrame."""
    with open(path, encoding="utf-8") as f:
        records = json.load(f)
    orders = pd.DataFrame(records)
    logger.info("Read %s order rows from %s", len(orders), path)
    return orders


def get_products_from_api(url=config.PRODUCTS_API_URL):
    """Ask the REST API for the products and return them as a DataFrame."""
    response = requests.get(url, timeout=20)
    # if the status code is not 200 this line raises an error, so the task fails and Airflow retries it
    response.raise_for_status()
    data = response.json()
    products = pd.DataFrame(data["products"])
    logger.info("Got %s products from the API", len(products))
    return products


def run():
    """Run the Extract task: read the sources and save the raw data in the staging folder."""
    config.make_folders()
    logger.info("Extract started")
    read_customers_csv().to_csv(config.STAGING_DIR / "raw_customers.csv", index=False)
    read_orders_json().to_csv(config.STAGING_DIR / "raw_orders.csv", index=False)
    get_products_from_api().to_csv(config.STAGING_DIR / "raw_products.csv", index=False)
    logger.info("Extract finished")
