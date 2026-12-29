"""Create orderflow.duckdb, a small synthetic OrderFlow warehouse.

Usage:
    python setup_orderflow.py            create the database
    python setup_orderflow.py --reset    delete it and create it again

All data is generated. No real customers, emails or orders.
The same data is produced every time, so results can be reproduced.
"""

import argparse
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import duckdb

DB_PATH = Path(__file__).with_name("orderflow.duckdb")
SEED = 42
CUSTOMER_COUNT = 500
FIRST_DAY = date(2024, 1, 1)
LAST_DAY = date(2026, 12, 28)

COUNTRIES = ["IN", "US", "GB", "DE", "AE", "SG"]
STATUSES = ["delivered", "shipped", "placed", "cancelled", "refunded"]
STATUS_WEIGHTS = [74, 6, 4, 9, 7]
PAYMENT_METHODS = ["card", "upi", "wallet", "bank_transfer"]

PRODUCTS = [
    (1, "Notebook", "stationery", 450),
    (2, "Desk Lamp", "home", 3200),
    (3, "Water Bottle", "home", 1800),
    (4, "Backpack", "travel", 6500),
    (5, "Headphones", "electronics", 12900),
    (6, "Keyboard", "electronics", 8900),
    (7, "Travel Pillow", "travel", 2400),
    (8, "Pen Set", "stationery", 1200),
    (9, "Smart Plug", "electronics", 2900),
    (10, "Office Chair", "home", 24500),
]

DDL = """
CREATE TABLE dim_customers (
    customer_id   INTEGER PRIMARY KEY,
    customer_name VARCHAR NOT NULL,
    email         VARCHAR NOT NULL,
    country       VARCHAR NOT NULL,
    signup_date   DATE    NOT NULL
);

CREATE TABLE dim_products (
    product_id       INTEGER PRIMARY KEY,
    product_name     VARCHAR NOT NULL,
    category         VARCHAR NOT NULL,
    unit_price_minor BIGINT  NOT NULL
);

CREATE TABLE fct_orders (
    order_id       INTEGER PRIMARY KEY,
    customer_id    INTEGER NOT NULL,
    product_id     INTEGER NOT NULL,
    quantity       INTEGER NOT NULL,
    amount_minor   BIGINT  NOT NULL,
    order_status   VARCHAR NOT NULL,
    payment_method VARCHAR NOT NULL,
    order_date     DATE    NOT NULL
);

CREATE VIEW daily_kpis AS
SELECT
    order_date,
    COUNT(*)                  AS order_count,
    SUM(amount_minor) / 100.0 AS gross_revenue
FROM fct_orders
GROUP BY order_date;
"""


def random_day(rng, start, end):
    return start + timedelta(days=rng.randint(0, (end - start).days))


def build_customers(rng):
    rows = []
    for customer_id in range(1, CUSTOMER_COUNT + 1):
        rows.append(
            (
                customer_id,
                f"Customer {customer_id:04d}",
                f"customer{customer_id:04d}@example.com",
                rng.choice(COUNTRIES),
                random_day(rng, FIRST_DAY, LAST_DAY - timedelta(days=30)),
            )
        )
    return rows


def orders_for_customer(rng):
    """Most customers order a little, a few order a lot, some never order."""
    group = rng.choices(["none", "light", "regular", "heavy"], [10, 45, 33, 12])[0]
    if group == "none":
        return 0
    if group == "light":
        return rng.randint(1, 4)
    if group == "regular":
        return rng.randint(5, 14)
    return rng.randint(15, 45)


def build_orders(rng, customers):
    orders = []
    for customer_id, _, _, _, signup_date in customers:
        for _ in range(orders_for_customer(rng)):
            product_id, _, _, unit_price = rng.choice(PRODUCTS)
            quantity = rng.choices([1, 2, 3, 4], [60, 25, 10, 5])[0]
            orders.append(
                (
                    customer_id,
                    product_id,
                    quantity,
                    unit_price * quantity,
                    rng.choices(STATUSES, STATUS_WEIGHTS)[0],
                    rng.choice(PAYMENT_METHODS),
                    random_day(rng, signup_date, LAST_DAY),
                )
            )
    orders.sort(key=lambda row: (row[6], row[0]))
    return [(order_id, *row) for order_id, row in enumerate(orders, start=1)]


def main():
    parser = argparse.ArgumentParser(description="Create the OrderFlow database.")
    parser.add_argument(
        "--reset", action="store_true", help="delete the existing database first"
    )
    args = parser.parse_args()

    if DB_PATH.exists():
        if not args.reset:
            sys.exit(
                f"{DB_PATH.name} already exists. "
                "Use --reset to delete it and start again."
            )
        DB_PATH.unlink()

    rng = random.Random(SEED)
    customers = build_customers(rng)
    orders = build_orders(rng, customers)

    with duckdb.connect(str(DB_PATH)) as con:
        con.execute(DDL)
        con.execute("BEGIN")
        con.executemany("INSERT INTO dim_customers VALUES (?, ?, ?, ?, ?)", customers)
        con.executemany("INSERT INTO dim_products VALUES (?, ?, ?, ?)", PRODUCTS)
        con.executemany(
            "INSERT INTO fct_orders VALUES (?, ?, ?, ?, ?, ?, ?, ?)", orders
        )
        con.execute("COMMIT")

    print(f"Created {DB_PATH.name}")
    print(f"  dim_customers: {len(customers)} rows")
    print(f"  dim_products:  {len(PRODUCTS)} rows")
    print(f"  fct_orders:    {len(orders)} rows")


if __name__ == "__main__":
    main()
