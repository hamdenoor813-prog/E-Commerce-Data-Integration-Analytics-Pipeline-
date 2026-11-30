"""Airflow DAG of the e-commerce pipeline.

Order of the tasks: Extract -> Validate -> Transform -> Load -> Quality Check
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator

# add the project folder to the python path so that "from etl import ..." works
PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(PROJECT_DIR))

from etl import extract, validate, transform, load, quality_check  # noqa: E402

# settings for all the tasks: if a task fails, Airflow tries again after 30 seconds (3 times)
default_args = {
    "owner": "depi-team",
    "retries": 3,
    "retry_delay": timedelta(seconds=30),
}

with DAG(
    dag_id="ecommerce_pipeline",
    description="Collect, clean and load e-commerce data into a star schema",
    default_args=default_args,
    start_date=datetime(2026, 10, 1),
    schedule="@daily",      # run once every day
    catchup=False,          # do not run the old days that were missed
    tags=["ecommerce", "depi"],
) as dag:

    extract_task = PythonOperator(task_id="extract", python_callable=extract.run)

    # wrong data will not become right if we try again, so there is no retry here
    validate_task = PythonOperator(task_id="validate", python_callable=validate.run, retries=0)

    transform_task = PythonOperator(task_id="transform", python_callable=transform.run)

    load_task = PythonOperator(task_id="load", python_callable=load.run)

    quality_check_task = PythonOperator(task_id="quality_check", python_callable=quality_check.run, retries=0)

    extract_task >> validate_task >> transform_task >> load_task >> quality_check_task
