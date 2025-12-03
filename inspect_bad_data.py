import sqlite3
import pandas as pd

db_path = "breeze_nifty.db"
symbol = "NIFTY_20240201_21450_PE"
target_time = "2024-01-31 15:30:00"

try:
    conn = sqlite3.connect(db_path)

    # Check specific record
    query = f"SELECT * FROM options_intraday WHERE symbol='{symbol}' AND time LIKE '2024-01-31%'"
    df = pd.read_sql_query(query, conn)

    print(f"Data for {symbol} on 2024-01-31:")
    print(df.tail())

    # Check for high prices
    high_prices = df[df['close'] > 5000]
    if not high_prices.empty:
        print("\nFound suspicious prices:")
        print(high_prices)
    else:
        print("\nNo prices > 5000 found.")

    conn.close()

except Exception as e:
    print(f"Error: {e}")
