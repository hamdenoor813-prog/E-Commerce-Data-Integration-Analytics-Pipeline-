"""Settings of the project: folder paths, the API address and the logger."""
import logging
from pathlib import Path

# the main folder of the project (one level above the etl folder)
BASE_DIR = Path(__file__).resolve().parent.parent

# input files
INPUT_DIR = BASE_DIR / "data" / "input"
CUSTOMERS_FILE = INPUT_DIR / "customers.csv"
ORDERS_FILE = INPUT_DIR / "orders.json"

# the REST API that gives us the products
PRODUCTS_API_URL = "https://dummyjson.com/products?limit=0&select=id,title,price,category,rating"

# the tasks pass their data to each other through these files
STAGING_DIR = BASE_DIR / "data" / "staging"

# the database file
OUTPUT_DIR = BASE_DIR / "data" / "output"
DB_FILE = OUTPUT_DIR / "ecommerce.db"

# the SQL scripts
SQL_DIR = BASE_DIR / "sql"

# log file
LOG_DIR = BASE_DIR / "logs"
LOG_FILE = LOG_DIR / "pipeline.log"


def make_folders():
    """Create the folders that the pipeline writes to."""
    for folder in (STAGING_DIR, OUTPUT_DIR, LOG_DIR):
        folder.mkdir(parents=True, exist_ok=True)


def get_logger(name):
    """Return a logger that writes to the screen and to logs/pipeline.log."""
    make_folders()
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        form = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
        file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
        file_handler.setFormatter(form)
        logger.addHandler(file_handler)
        screen_handler = logging.StreamHandler()
        screen_handler.setFormatter(form)
        logger.addHandler(screen_handler)
    return logger
