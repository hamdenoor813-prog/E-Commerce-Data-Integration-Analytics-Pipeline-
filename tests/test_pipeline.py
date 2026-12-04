"""Tests of the pipeline (they follow the test plan T-01 ... T-14 in the System Analysis & Design document).

Run them with:  python -m pytest tests -v
The tests use a temporary folder, so they never touch the real database.
"""
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etl import config, extract, load, quality_check, transform, validate  # noqa: E402


@pytest.fixture()
def temp_folders(tmp_path, monkeypatch):
    """Point the pipeline to a temporary staging folder and a temporary database."""
    monkeypatch.setattr(config, "STAGING_DIR", tmp_path / "staging")
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path / "output")
    monkeypatch.setattr(config, "DB_FILE", tmp_path / "output" / "test.db")
    (tmp_path / "staging").mkdir()
    (tmp_path / "output").mkdir()
    return tmp_path


def fake_products():
    return pd.DataFrame({
        "id": [1, 2], "title": ["Pen", "Book"], "price": [10.0, 20.5],
        "category": ["office", "school-books"], "rating": [4.5, 3.9],
    })


def fake_customers():
    return pd.DataFrame({
        "customer_id": ["1", "2", "2", "3", None],
        "first_name": [" ahmed ", "SARA", "sara", "Omar", "Ghost"],
        "last_name": ["Ali", "Hamdy", "HAMDY", "Said", "User"],
        "email": ["A@X.COM ", None, None, "o@x.com", "g@x.com"],
        "phone": ["+20 100 123 4567", "0100-123-4567", "0100-123-4567", None, "010"],
        "city": ["cairo", "giza", "giza", "luxor", "cairo"],
        "country": ["EGYPT", "eg", "eg", "Egypt", "Egypt"],
        "signup_date": ["2025-01-05", "05/03/2025", "05/03/2025", "Mar 07, 2025", None],
    })


def fake_orders():
    return pd.DataFrame({
        "order_id": ["100", "100", "101", "101", "102", "103", "104"],
        "customer_id": ["1", "1", "2", "2", "3", "999", "1"],
        "product_id": ["1", "1", "2", "2", "1", "1", "2"],
        "quantity": ["2", "2", "1", None, "3", "1", "1"],
        "order_date": ["2026-08-01", "2026-08-01", "02/08/2026", "02/08/2026", "Aug 03, 2026", "2026-08-04", ""],
        "status": ["Delivered", "Delivered", "SHIPPED", "SHIPPED", None, "pending", "pending"],
    })


# ---------------------------------------------------------------- unit tests
def test_t01_read_customers_csv(temp_folders):
    path = temp_folders / "customers.csv"
    fake_customers().to_csv(path, index=False)
    assert len(extract.read_customers_csv(path)) == 5


def test_t02_read_orders_json(temp_folders):
    path = temp_folders / "orders.json"
    path.write_text(json.dumps(fake_orders().to_dict(orient="records")), encoding="utf-8")
    assert len(extract.read_orders_json(path)) == 7


def test_t03_get_products_from_api():
    try:
        products = extract.get_products_from_api()
    except Exception as error:
        pytest.skip(f"The API is not reachable now: {error}")
    assert len(products) > 0


def test_t03b_saved_api_response_can_be_processed():
    """A saved copy of the API answer, so we can test our code when the API is down."""
    with open(config.INPUT_DIR / "products_api_sample.json", encoding="utf-8") as f:
        products = pd.DataFrame(json.load(f)["products"])
    validate.validate_products(products)
    clean = transform.clean_products(products)
    assert len(clean) == 20
    assert list(clean.columns) == ["product_id", "title", "category", "price", "rating"]


def test_t04_api_failure_raises_error():
    # a wrong address makes the function raise an error, so the Airflow task fails and is retried
    with pytest.raises(Exception):
        extract.get_products_from_api("https://dummyjson.com/this-address-does-not-exist")


def test_t05_missing_required_column():
    customers = fake_customers().drop(columns=["email"])
    with pytest.raises(ValueError, match="missing required columns"):
        validate.validate_customers(customers)


def test_t06_remove_duplicates():
    customers = transform.clean_customers(fake_customers())
    assert customers["customer_id"].is_unique
    orders = transform.clean_orders(fake_orders())
    assert not orders.duplicated().any()


def test_t06b_same_product_twice_with_different_values():
    customers = transform.clean_customers(fake_customers())
    products = transform.clean_products(pd.DataFrame(
        {"id": [1], "title": ["Pen"], "price": [10.0], "category": ["office"], "rating": [4.5]}))
    cid = int(customers["customer_id"].iloc[0])
    line = {"order_id": 1, "customer_id": cid, "product_id": 1, "quantity": 1, "order_date": "2026-01-01", "status": "delivered"}
    same_twice = pd.DataFrame([line, line])
    different = pd.DataFrame([line, {**line, "quantity": 5}])
    # the same row twice is removed by clean_orders, so it is not a problem
    fact = transform.build_fact_sales(transform.clean_orders(same_twice.astype(str)), customers, products)
    assert len(fact) == 1
    # same order and product with a different quantity is a real problem
    with pytest.raises(ValueError, match="Same product twice"):
        transform.build_fact_sales(transform.clean_orders(different.astype(str)), customers, products)


def test_t07_handle_missing_values():
    customers = transform.clean_customers(fake_customers())
    for col in ["customer_id", "first_name", "last_name", "email", "phone", "city", "country"]:
        assert customers[col].notna().all()
    orders = transform.clean_orders(fake_orders())
    assert orders[["order_id", "customer_id", "product_id", "quantity", "order_date", "status"]].notna().all().all()


def test_t08_standardize_formats():
    customers = transform.clean_customers(fake_customers())
    assert customers["phone"].iloc[0] == "01001234567"
    assert set(customers["country"]) == {"Egypt"}
    assert customers["first_name"].iloc[0] == "Ahmed"
    dates = customers["signup_date"].dropna()
    assert dates.str.fullmatch(r"\d{4}-\d{2}-\d{2}").all()
    orders = transform.clean_orders(fake_orders())
    assert orders["order_date"].str.fullmatch(r"\d{4}-\d{2}-\d{2}").all()


# ---------------------------------------------------------------- integration tests
def build_database(conn):
    customers = transform.clean_customers(fake_customers())
    products = transform.clean_products(fake_products())
    orders = transform.clean_orders(fake_orders())
    dim_date = transform.build_dim_date(orders["order_date"])
    fact = transform.build_fact_sales(orders, customers, products)
    load.create_tables(conn)
    load.create_indexes(conn)
    load.create_views(conn)
    load.load_dimensions(conn, customers, products, dim_date)
    load.load_fact_sales(conn, fact)
    conn.commit()
    return fact


def test_t09_load_into_database(temp_folders):
    conn = load.connect()
    fact = build_database(conn)
    assert conn.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0] == len(fact)
    assert conn.execute("SELECT COUNT(*) FROM dim_customer").fetchone()[0] == 3
    assert conn.execute("SELECT COUNT(*) FROM dim_product").fetchone()[0] == 2
    conn.close()


def test_t10_incremental_loading(temp_folders):
    conn = load.connect()
    fact = build_database(conn)
    first_count = conn.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0]
    build_database(conn)  # the same data a second time
    assert conn.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0] == first_count == len(fact)
    conn.close()


def test_t11_views_return_rows(temp_folders):
    conn = load.connect()
    build_database(conn)
    for view in ["v_sales_by_category", "v_sales_by_month", "v_top_customers"]:
        assert len(conn.execute(f"SELECT * FROM {view}").fetchall()) > 0
    conn.close()


def test_t12_quality_check_finds_a_problem(temp_folders):
    conn = load.connect()
    fact = build_database(conn)
    fact.to_csv(config.STAGING_DIR / "clean_fact_sales.csv", index=False)
    assert quality_check.check_duplicates(conn) == []
    assert quality_check.check_row_counts(conn) == []
    # add a duplicate row by hand: the check must find it
    conn.execute("INSERT INTO fact_sales (order_id, customer_key, product_key, date_key, quantity, unit_price, "
                 "total_amount, order_status) SELECT order_id, customer_key, product_key, date_key, quantity, "
                 "unit_price, total_amount, order_status FROM fact_sales LIMIT 1")
    assert len(quality_check.check_duplicates(conn)) > 0
    conn.close()


def test_t13_full_pipeline_in_python(temp_folders):
    """Run all the steps one after the other (like the Airflow DAG does) with local test files."""
    fake_customers().to_csv(config.STAGING_DIR / "raw_customers.csv", index=False)
    fake_orders().to_csv(config.STAGING_DIR / "raw_orders.csv", index=False)
    fake_products().to_csv(config.STAGING_DIR / "raw_products.csv", index=False)
    validate.run()
    transform.run()
    load.run()
    quality_check.run()
    conn = sqlite3.connect(config.DB_FILE)
    assert conn.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0] > 0
    conn.close()


def test_t14_analyst_numbers_match(temp_folders):
    """The total of v_sales_by_month must be the same as the total of the source rows (without cancelled)."""
    conn = load.connect()
    fact = build_database(conn)
    expected = fact[fact["order_status"] != "cancelled"]["total_amount"].sum()
    from_view = conn.execute("SELECT SUM(total_sales) FROM v_sales_by_month").fetchone()[0]
    assert round(from_view, 2) == round(expected, 2)
    conn.close()
