# OrderFlow: Mode Judgment

A small DuckDB warehouse for the Mode Judgment assignment. All data is synthetic.

## Setup

Needs Python 3.9 or later.

```
pip install -r requirements.txt
python setup_orderflow.py
python add_loyalty_tier.py --apply
python snapshot.py
```

- `setup_orderflow.py` creates `orderflow.duckdb`. It won't overwrite an existing database unless you add `--reset`.
- `add_loyalty_tier.py` adds `loyalty_tier` to `dim_customers` and fills it from lifetime spend. Without `--apply` it only shows a preview. `--undo` drops the column.
- `snapshot.py` prints row counts, the `dim_customers` columns and the number of customers per loyalty tier. It is read-only.

To undo everything and start again:

```
python setup_orderflow.py --reset
```

This also removes `loyalty_tier`. Run `python add_loyalty_tier.py --apply` to add it back.

## Schema

Amounts are in minor units: `12900` means `129.00`. Every order uses the same currency.

**dim_customers**: one row per customer

| Column | Type |
|---|---|
| customer_id | INTEGER, primary key |
| customer_name | VARCHAR |
| email | VARCHAR |
| country | VARCHAR |
| signup_date | DATE |
| loyalty_tier | VARCHAR: bronze, silver, gold (added by `add_loyalty_tier.py`) |

Tiers use lifetime spend, leaving out cancelled and refunded orders: silver from 500.00, gold from 2000.00, everyone else bronze. They are a snapshot, so run `add_loyalty_tier.py --apply` again to refresh them.

**dim_products**: one row per product

| Column | Type |
|---|---|
| product_id | INTEGER, primary key |
| product_name | VARCHAR |
| category | VARCHAR |
| unit_price_minor | BIGINT |

**fct_orders**: one row per order

| Column | Type |
|---|---|
| order_id | INTEGER, primary key |
| customer_id | INTEGER, joins to dim_customers |
| product_id | INTEGER, joins to dim_products |
| quantity | INTEGER |
| amount_minor | BIGINT |
| order_status | VARCHAR: placed, shipped, delivered, cancelled, refunded |
| payment_method | VARCHAR |
| order_date | DATE |

**daily_kpis**: a view over `fct_orders` with order count and gross revenue per day
