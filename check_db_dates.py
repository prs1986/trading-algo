import sqlite3
import pandas as pd

db_path = "breeze_nifty.db"

try:
    conn = sqlite3.connect(db_path)

    # Check date range of data
    query = """
    SELECT
        MIN(time) as earliest_date,
        MAX(time) as latest_date,
        COUNT(DISTINCT substr(time, 1, 10)) as num_days,
        COUNT(DISTINCT symbol) as num_symbols,
        COUNT(*) as total_rows
    FROM options_intraday
    """

    summary = pd.read_sql_query(query, conn)
    print("Database Summary:")
    print(summary)

    # Check specific date ranges
    print("\nData by month:")
    query_monthly = """
    SELECT
        substr(time, 1, 7) as month,
        COUNT(DISTINCT symbol) as num_symbols,
        COUNT(*) as num_rows
    FROM options_intraday
    GROUP BY substr(time, 1, 7)
    ORDER BY month
    """

    monthly = pd.read_sql_query(query_monthly, conn)
    print(monthly)

    # Check for May 2024 specifically
    print("\nChecking for May 2024 data:")
    query_may = """
    SELECT DISTINCT substr(time, 1, 10) as date
    FROM options_intraday
    WHERE time LIKE '2024-05%'
    ORDER BY date
    """

    may_dates = pd.read_sql_query(query_may, conn)
    if not may_dates.empty:
        print(f"Found {len(may_dates)} days in May 2024:")
        print(may_dates)
    else:
        print("No data found for May 2024")

    # Check sample symbols for May 9, 2024
    print("\nSample symbols for 2024-05-09:")
    query_sample = """
    SELECT DISTINCT symbol
    FROM options_intraday
    WHERE time LIKE '2024-05-09%'
    LIMIT 10
    """

    sample = pd.read_sql_query(query_sample, conn)
    print(sample)

    conn.close()

except Exception as e:
    print(f"Error: {e}")
