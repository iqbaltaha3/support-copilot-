"""
build_tickets_db.py
--------------------
One-time setup script. Reads data/tickets.csv and loads it into a local
SQLite database (tickets.db) with a single `tickets` table.

The SQL tool (tools/sql_tool.py) queries this database at runtime.

Run this once before starting the agent:
    python setup/build_tickets_db.py
"""

import sqlite3
import pandas as pd
import os

# Paths are relative to the project root, not this file, so the script
# works no matter where it's called from as long as you run it from root.
DATA_PATH = "data/tickets.csv"
DB_PATH = "tickets.db"


def main():
    if not os.path.exists(DATA_PATH):
        raise FileNotFoundError(f"Could not find {DATA_PATH}. Run this script from the project root.")

    df = pd.read_csv(DATA_PATH)

    # Overwrite any existing db file so this script is safely re-runnable.
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    df.to_sql("tickets", conn, index=False, if_exists="replace")
    conn.close()

    print(f"Created {DB_PATH} with {len(df)} rows in the 'tickets' table.")
    print(f"Columns: {list(df.columns)}")


if __name__ == "__main__":
    main()
