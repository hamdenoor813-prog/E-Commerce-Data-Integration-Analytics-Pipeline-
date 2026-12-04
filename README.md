# E-Commerce Data Integration & Analytics Pipeline

Capstone project - Digital Egypt Pioneers Initiative (DEPI), Data Engineering track.

An automated pipeline that collects e-commerce data from different sources, cleans it, stores it in a
relational database (star schema) and prepares it for sales reporting. Apache Airflow runs the whole process.

## The problem

An e-commerce company gets product, customer and order data from different sources. The data has duplicates,
missing values and different formats. Analysts need one reliable central dataset for sales reports.

## Architecture

![Architecture](docs/architecture_diagram.png)

The pipeline is an Airflow DAG with five tasks that run in this order:

| # | Task | What it does | Code |
|---|------|--------------|------|
| 1 | Extract | Reads `customers.csv` and `orders.json`, gets the products from a REST API (DummyJSON) | `etl/extract.py` |
| 2 | Validate | Checks the structure of the data (empty data, missing columns) and logs row problems | `etl/validate.py` |
| 3 | Transform | Cleans the data with Pandas and prepares the star schema tables | `etl/transform.py` |
| 4 | Load | Creates the database and adds only the new rows (incremental loading) | `etl/load.py` |
| 5 | Quality Check | Checks the database: duplicates, missing values, row counts, foreign keys | `etl/quality_check.py` |

The tasks pass data to each other through files in `data/staging/`.
Every step writes logs (screen, `logs/pipeline.log` and the Airflow task log).
If a task fails, Airflow tries it again 3 times (30 seconds between tries). Validate and Quality Check are not
retried, because wrong data does not become right if we run it again.

## Database (star schema)

![ERD](docs/erd.png)

- `fact_sales` - one row for every product inside an order
- `dim_customer`, `dim_product`, `dim_date`
- Views: `v_sales_by_category`, `v_sales_by_month`, `v_top_customers` (cancelled orders are not counted as sales)
- Indexes on the foreign keys of `fact_sales`, on `order_id`, `customer_id` and `product_id`

The SQL is in the `sql/` folder.

## Folder structure

```
E-Commerce-Data-Integration-Analytics-Pipeline-/
├── dags/ecommerce_dag.py        the Airflow DAG
├── etl/                         the Python code of each step
│   ├── config.py                paths, API address and logger
│   ├── extract.py
│   ├── validate.py
│   ├── transform.py
│   ├── load.py
│   └── quality_check.py
├── sql/                         create_tables.sql, create_indexes.sql, create_views.sql
├── data/input/                  sample input files (customers.csv, orders.json) and a saved copy of
│                                the API answer (products_api_sample.json) for tests when the API is down
├── tests/test_pipeline.py       tests (T-01 ... T-14)
├── docs/                        diagrams, pipeline documentation, project documents (PDF) and Airflow screenshots
│   └── final/                   test plan and report, user manual, technical documentation,
│                                final presentation and infographic
├── requirements.txt
└── README.md
```

## System requirements

- Windows 10/11 with WSL2 (Ubuntu), or any Linux machine (Airflow does not run directly on Windows)
- Python 3.11 (Airflow 2.10.5 does not support the newest Python versions)
- Internet connection (to get the products from the API and to install the packages)

## Installation

All commands run inside the Ubuntu terminal.

1. Get the project:

   ```bash
   git clone https://github.com/hamdenoor813-prog/E-Commerce-Data-Integration-Analytics-Pipeline-.git
   cd E-Commerce-Data-Integration-Analytics-Pipeline-
   ```

2. Create a Python 3.11 environment (the tool `uv` installs Python 3.11 without `sudo`):

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   source $HOME/.local/bin/env
   uv venv ~/airflow-venv --python 3.11
   source ~/airflow-venv/bin/activate
   ```

3. Install the packages and Apache Airflow 2.10.5:

   ```bash
   uv pip install -r requirements.txt
   uv pip install "apache-airflow==2.10.5" \
     --constraint https://raw.githubusercontent.com/apache/airflow/constraints-2.10.5/constraints-3.11.txt
   ```

## Configuration

Tell Airflow where the DAG is (run this in the project folder):

```bash
export AIRFLOW_HOME=~/airflow
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__DAGS_FOLDER="$(pwd)/dags"
```

The paths of the data files, the database and the API address are in `etl/config.py`.

## Run the project

1. Start Airflow (it creates the database and an `admin` user; the password is written in
   `~/airflow/standalone_admin_password.txt`):

   ```bash
   airflow standalone
   ```

2. Open <http://localhost:8080> and log in as `admin`.
3. Turn on the DAG `ecommerce_pipeline` and press the **Trigger** button (the DAG also runs every day).
4. Open the Grid or Graph view. A run is successful when the five tasks are green.
5. The database is created in `data/output/ecommerce.db`. Open it with Python or any SQLite tool:

   ```bash
   python -c "import sqlite3; c = sqlite3.connect('data/output/ecommerce.db'); print(c.execute('SELECT * FROM v_sales_by_month').fetchall())"
   ```

You can also run one step without Airflow, for example `python -c "from etl import extract; extract.run()"`.

## Run the tests

```bash
python -m pytest tests -v
```

The tests use a temporary folder, so they do not change the real database. `test_t03` needs the internet.

## Team workflow (branching strategy)

We use feature branching (also called GitHub Flow):

1. The branch `main` always has working code. Nobody writes on `main` directly.
2. Every member works on his or her own branch, which is created from `main`.
3. When a part is ready, the member pushes the branch and opens a Pull Request to `main`.
4. Another member reads the Pull Request. After the review it is merged into `main` and the branch is deleted.

| Branch | Part of the project | Member |
|--------|---------------------|--------|
| `feature/extract` | Extract (`etl/extract.py`) | عامر محمد صبري صابر احمد |
| `feature/validate` | Validate (`etl/validate.py`) | حسانين رمضان محمد صبره |
| `feature/transform` | Transform (`etl/transform.py`) | هدي نصر اسماعيل صالح |
| `feature/database-load` | Database and Load (`sql/create_tables.sql`, `etl/load.py`) | نوران حمدي شوقي راغب |
| `feature/sql-quality` | SQL views, indexes and Quality Check (`sql/create_views.sql`, `sql/create_indexes.sql`, `etl/quality_check.py`) | عبدالرحمن محمد أحمد صبري |
| `feature/airflow-dag` | Airflow DAG, logging and retry (`dags/ecommerce_dag.py`) | احمد محمد ربيع عبد الغفور |

Rules:

- Before starting new work, get the latest `main` (`git pull`).
- A commit message says clearly what was done, for example `Add function to read orders JSON`.
- A Pull Request description says what was added and how it was tested (for example, which tests were run).

Example of one round of work:

```bash
git checkout main
git pull
git checkout -b feature/extract
# write the code, then:
git add .
git commit -m "Add function to read customers CSV"
git push origin feature/extract
# then open a Pull Request on GitHub
```

## Results on the sample data

The sample data is dirty on purpose: 71 customer rows, 227 order rows and 194 products.

| Step | Result |
|------|--------|
| Customers | 71 rows in, 60 rows out (duplicates and rows without id or name removed) |
| Orders | 227 rows in, 212 rows out (duplicates and rows without date or quantity removed) |
| Orders of unknown customers or products | 5 rows removed |
| Loaded into `fact_sales` | 207 rows |
| Second run on the same data | 0 new rows (no duplicates) |
| Time of a full Airflow run | about 30 seconds |

Screenshots of successful Airflow runs are in `docs/screenshots/`.

More details about each step are in [docs/pipeline_documentation.md](docs/pipeline_documentation.md).
