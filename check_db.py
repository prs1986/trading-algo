import sqlite3
import pandas as pd
from pathlib import Path

db_path = Path("breeze_nifty.db")
if not db_path.exists():
    print(f"Database not found at {db_path.absolute()}")
    exit(1)

try:
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()

    # List tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    print(f"Tables in database: {tables}")

    if ('options_intraday',) in tables:
        # Check schema
        cursor.execute("PRAGMA table_info(options_intraday)")
        columns = cursor.fetchall()
        print("\nColumns in options_intraday:")
        for col in columns:
            print(f"  {col[1]} ({col[2]})")

        # Check sample data
        print("\nSample data:")
        df = pd.read_sql_query("SELECT * FROM options_intraday LIMIT 5", conn)
        print(df)

        # Check specific symbol format
        print("\nChecking symbol format:")
        cursor.execute("SELECT DISTINCT symbol FROM options_intraday LIMIT 5")
        symbols = cursor.fetchall()
        print(f"  Symbols: {[s[0] for s in symbols]}")

    conn.close()

except Exception as e:
    print(f"Error inspecting database: {e}")
