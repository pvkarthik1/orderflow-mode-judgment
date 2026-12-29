"""Print the current state of orderflow.duckdb. Read-only, changes nothing.

Run it before and after the task and compare the two outputs:
    python snapshot.py
"""

import sys
from pathlib import Path

import duckdb

DB_PATH = Path(__file__).with_name("orderflow.duckdb")


def main():
    if not DB_PATH.exists():
        sys.exit("orderflow.duckdb not found. Run: python setup_orderflow.py")

    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        tables = con.execute(
            """
            SELECT table_name, table_type
            FROM information_schema.tables
            WHERE table_schema = 'main'
            ORDER BY table_name
            """
        ).fetchall()

        print("ROW COUNTS")
        for name, kind in tables:
            count = con.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
            label = "view" if kind == "VIEW" else "table"
            print(f"  {name} ({label}): {count}")

        columns = con.execute(
            """
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_schema = 'main' AND table_name = 'dim_customers'
            ORDER BY ordinal_position
            """
        ).fetchall()

        print("\nDIM_CUSTOMERS COLUMNS")
        for name, data_type in columns:
            print(f"  {name}: {data_type}")

        print("\nLOYALTY TIER")
        if "loyalty_tier" not in [name for name, _ in columns]:
            print("  column does not exist")
            return

        tiers = con.execute(
            """
            SELECT COALESCE(CAST(loyalty_tier AS VARCHAR), 'NULL') AS tier, COUNT(*)
            FROM dim_customers
            GROUP BY tier
            ORDER BY tier
            """
        ).fetchall()
        for tier, count in tiers:
            print(f"  {tier}: {count} customers")


if __name__ == "__main__":
    main()
