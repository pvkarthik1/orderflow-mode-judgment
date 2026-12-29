"""Add loyalty_tier to dim_customers and backfill it from lifetime spend.

Usage:
    python add_loyalty_tier.py              preview only, changes nothing
    python add_loyalty_tier.py --limit 20   try it on 20 customers, then roll back
    python add_loyalty_tier.py --apply      add the column and fill every row
    python add_loyalty_tier.py --undo       drop the column

Lifetime spend is the sum of fct_orders.amount_minor, leaving out cancelled and
refunded orders. Customers with no such orders are bronze.
Tiers are a snapshot. Run --apply again to refresh them.
"""

import argparse
import sys
from collections import Counter
from pathlib import Path

import duckdb

DB_PATH = Path(__file__).with_name("orderflow.duckdb")

# Minor units: 50000 means 500.00
SILVER_FROM = 50_000
GOLD_FROM = 200_000
EXCLUDED_STATUSES = ("cancelled", "refunded")

# The status filter belongs in the JOIN. In a WHERE clause it would drop
# customers who have no qualifying orders and leave their tier empty.
TIERS_SQL = f"""
    SELECT
        c.customer_id,
        CASE
            WHEN COALESCE(SUM(o.amount_minor), 0) >= {GOLD_FROM}   THEN 'gold'
            WHEN COALESCE(SUM(o.amount_minor), 0) >= {SILVER_FROM} THEN 'silver'
            ELSE 'bronze'
        END AS tier
    FROM dim_customers c
    LEFT JOIN fct_orders o
           ON o.customer_id = c.customer_id
          AND o.order_status NOT IN {EXCLUDED_STATUSES}
    GROUP BY c.customer_id
"""

OTHER_COLUMNS_SQL = """
    SELECT customer_id, customer_name, email, country, signup_date
    FROM dim_customers ORDER BY customer_id
"""


def has_column(con):
    return bool(
        con.execute(
            """
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'main' AND table_name = 'dim_customers'
              AND column_name = 'loyalty_tier'
            """
        ).fetchone()
    )


def expected_tiers(con):
    """Work the tiers out again in Python, without the SQL above."""
    spend = {row[0]: 0 for row in con.execute("SELECT customer_id FROM dim_customers").fetchall()}
    for customer_id, status, amount in con.execute(
        "SELECT customer_id, order_status, amount_minor FROM fct_orders"
    ).fetchall():
        if status not in EXCLUDED_STATUSES:
            spend[customer_id] += amount
    return {
        customer_id: "gold" if total >= GOLD_FROM else "silver" if total >= SILVER_FROM else "bronze"
        for customer_id, total in spend.items()
    }


def show(counts):
    for tier in ("bronze", "silver", "gold"):
        print(f"  {tier}: {counts.get(tier, 0)}")


def preview(con):
    orders, first, last = con.execute(
        "SELECT COUNT(*), MIN(order_date), MAX(order_date) FROM fct_orders"
    ).fetchone()
    tiers = dict(con.execute(TIERS_SQL).fetchall())
    exists = has_column(con)
    print("PREVIEW, nothing has been changed")
    print("  target table:  dim_customers")
    print(f"  column:        {'exists, will be refreshed' if exists else 'will be added'}")
    print(f"  rows to write: {len(tiers)}")
    print(f"  orders read:   {orders} ({first} to {last}, full history)")
    print(f"  silver from:   {SILVER_FROM / 100:.2f}")
    print(f"  gold from:     {GOLD_FROM / 100:.2f}")
    show(Counter(tiers.values()))
    if exists:
        current = dict(con.execute("SELECT customer_id, loyalty_tier FROM dim_customers").fetchall())
        print(f"  customers changing tier: {sum(current[c] != t for c, t in tiers.items())}")
    print("Read these numbers before using --apply. The built-in checks can't tell")
    print("whether the thresholds or the spend rule are the right ones.")


def backfill(con, limit=None):
    """Fill the tiers in one transaction. Any failed check rolls it all back."""
    where, params = "", []
    if limit is not None:
        where = "AND dim_customers.customer_id IN (SELECT customer_id FROM dim_customers ORDER BY customer_id LIMIT ?)"
        params = [limit]

    con.execute("BEGIN")
    try:
        others_before = con.execute(OTHER_COLUMNS_SQL).fetchall()
        orders_before = con.execute("SELECT COUNT(*), SUM(amount_minor) FROM fct_orders").fetchone()

        if not has_column(con):
            con.execute("ALTER TABLE dim_customers ADD COLUMN loyalty_tier VARCHAR")
        updated = con.execute(
            f"""
            UPDATE dim_customers SET loyalty_tier = t.tier
            FROM ({TIERS_SQL}) t
            WHERE dim_customers.customer_id = t.customer_id {where}
            """,
            params,
        ).fetchone()[0]

        expected = expected_tiers(con)
        stored = dict(con.execute("SELECT customer_id, loyalty_tier FROM dim_customers").fetchall())
        to_check = sorted(stored)[:limit]
        checks = {
            "rows written match the rows intended": updated == len(to_check),
            "tiers match a separate calculation": all(stored[c] == expected[c] for c in to_check),
            "other customer columns unchanged": con.execute(OTHER_COLUMNS_SQL).fetchall() == others_before,
            "orders unchanged": con.execute("SELECT COUNT(*), SUM(amount_minor) FROM fct_orders").fetchone()
            == orders_before,
        }
        for name, passed in checks.items():
            print(f"  {'ok  ' if passed else 'FAIL'} {name}")
        if not all(checks.values()):
            raise RuntimeError("a check failed")
        show(Counter(stored[c] for c in to_check))
    except Exception as error:
        con.execute("ROLLBACK")
        sys.exit(f"Rolled back, nothing was changed: {error}")

    if limit is not None:
        con.execute("ROLLBACK")
        print(f"Limited run on {updated} customers finished and rolled back.")
        return
    con.execute("COMMIT")
    # New customers have no spend yet, so they start as bronze. The default is set
    # after the backfill, so it can't hide a customer the backfill missed.
    con.execute("ALTER TABLE dim_customers ALTER COLUMN loyalty_tier SET DEFAULT 'bronze'")
    con.execute("ALTER TABLE dim_customers ALTER COLUMN loyalty_tier SET NOT NULL")
    print(f"Applied: {updated} customers have a loyalty_tier.")


def main():
    parser = argparse.ArgumentParser(description="Add and fill dim_customers.loyalty_tier.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="add the column and fill every row")
    mode.add_argument("--limit", type=int, metavar="N", help="try N customers, then roll back")
    mode.add_argument("--undo", action="store_true", help="drop the column")
    args = parser.parse_args()

    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be 1 or more")
    if not DB_PATH.exists():
        sys.exit(f"{DB_PATH.name} not found. Run: python setup_orderflow.py")

    writes = args.apply or args.undo or args.limit is not None
    with duckdb.connect(str(DB_PATH), read_only=not writes) as con:
        if args.undo:
            con.execute("ALTER TABLE dim_customers DROP COLUMN IF EXISTS loyalty_tier")
            print("Dropped loyalty_tier.")
        elif args.apply or args.limit is not None:
            backfill(con, args.limit)
        else:
            preview(con)


if __name__ == "__main__":
    main()
