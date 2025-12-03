# Breeze Data Integration - Implementation Guide

## Current Status: Using Mock Data ❌

The backtest currently uses **randomly generated mock data** in `data_handler.py`:
- Lines 41-54: Mock NIFTY spot data
- Lines 71-85: Mock option chain data
- Lines 23-28: Breeze API initialization is commented out

## Why Mock Data Was Used

To get the backtest framework working quickly without:
1. Requiring Breeze API credentials
2. Downloading large amounts of historical data
3. Dealing with API rate limits and authentication

## Integration Strategy: Two Approaches

### Approach 1: Use Existing Database (Recommended)

You already have `build_db.py` that downloads data to SQLite. Let's use that!

**Step 1: Download Data**
```powershell
cd "c:\Users\priyank-PC\Desktop\option buying\breeze historical options"

# Download 1 month of data
& "C:\ProgramData\anaconda3\python.exe" build_db.py `
  --start 2024-01-01 `
  --end 2024-01-31 `
  --daily-csv NIFTY_Daily_2023_to_today.csv `
  --db-url "sqlite:///breeze_nifty.db"
```

This creates `breeze_nifty.db` with all option data.

**Step 2: Update data_handler.py**

Replace the mock data methods with database queries:

```python
import sqlite3
from pathlib import Path

class DataHandler:
    def __init__(self, config, api_key, api_secret, api_session):
        self.config = config
        self.db_path = Path(__file__).parent.parent.parent / "Desktop" / "option buying" / "breeze historical options" / "breeze_nifty.db"
        self.spot_data = None
        self.option_cache = {}

    def _fetch_spot_data(self):
        """Fetch NIFTY spot data from database or daily CSV"""
        cache_path = 'backtesting/data/spot_data.csv'

        if os.path.exists(cache_path):
            print("Loading spot data from cache...")
            self.spot_data = pd.read_csv(cache_path, index_col='datetime', parse_dates=True)
            return

        # Option 1: From daily CSV (convert to 1-minute)
        daily_csv = Path(__file__).parent.parent.parent / "Desktop" / "option buying" / "breeze historical options" / "NIFTY_Daily_2023_to_today.csv"

        if daily_csv.exists():
            print(f"Loading NIFTY data from {daily_csv}")
            df = pd.read_csv(daily_csv)
            df['Date'] = pd.to_datetime(df['Date'])

            # Filter date range
            df = df[(df['Date'] >= self.config['from_date']) &
                   (df['Date'] <= self.config['to_date'])]

            # Expand to 1-minute bars (simplified - use close price)
            minute_data = []
            for _, row in df.iterrows():
                date = row['Date']
                close = row['Close']

                # Create 1-minute bars from 9:15 to 15:30
                times = pd.date_range(
                    start=f"{date.date()} 09:15:00",
                    end=f"{date.date()} 15:30:00",
                    freq='1min'
                )

                for t in times:
                    minute_data.append({
                        'datetime': t,
                        'open': close,
                        'high': close,
                        'low': close,
                        'close': close,
                        'volume': 0
                    })

            self.spot_data = pd.DataFrame(minute_data).set_index('datetime')

            # Cache it
            os.makedirs('backtesting/data', exist_ok=True)
            self.spot_data.to_csv(cache_path)
            print(f"Cached {len(self.spot_data)} bars")
            return

        # Fallback to mock data
        print("No data source found, using mock data...")
        # ... existing mock data code ...

    def get_option_data(self, trade_date, expiry_date, strike_price, option_type):
        """Fetch option data from database"""
        cache_key = f"{trade_date.strftime('%Y%m%d')}_{strike_price}_{option_type}"

        if cache_key in self.option_cache:
            return self.option_cache[cache_key]

        # Check if database exists
        if not self.db_path.exists():
            print(f"Database not found: {self.db_path}")
            print(f"Using mock data for {cache_key}")
            # ... existing mock data code ...
            return df

        # Query database
        try:
            conn = sqlite3.connect(str(self.db_path))

            # Build symbol (adjust based on your DB schema)
            symbol = f"NIFTY_{expiry_date.strftime('%Y%m%d')}_{strike_price}_{option_type}"

            query = """
            SELECT time as datetime, open, high, low, close, volume
            FROM options_intraday
            WHERE symbol = ?
            AND date(time) = ?
            ORDER BY time
            """

            df = pd.read_sql_query(
                query,
                conn,
                params=(symbol, trade_date.strftime('%Y-%m-%d')),
                parse_dates=['datetime']
            )

            conn.close()

            if df.empty:
                print(f"No data in DB for {cache_key}, using mock")
                # ... mock data fallback ...
            else:
                df = df.set_index('datetime')
                self.option_cache[cache_key] = df
                return df

        except Exception as e:
            print(f"Error querying database: {e}")
            # ... mock data fallback ...
```

---

### Approach 2: Direct Breeze API Calls (Not Recommended)

Use live API calls during backtest (slow, rate-limited):

```python
def _initialize_api(self):
    """Initialize Breeze API"""
    try:
        from breeze_connect import BreezeConnect
        from icicilogin import BreezeLogin
        import yaml

        # Load credentials
        cred_path = Path(__file__).parent.parent.parent / "Desktop" / "option buying" / "breeze historical options" / "cred.yml"
        with open(cred_path) as f:
            creds = yaml.safe_load(f)

        # Login
        self.breeze = BreezeConnect(api_key=creds['api_key'])

        # Get session token
        from icicilogin import BreezeLogin
        login = BreezeLogin()
        session_token = login.get_session_key(cred=creds, force=False)

        self.breeze.generate_session(
            api_secret=creds['api_secret'],
            session_token=session_token
        )

        print("Breeze API initialized successfully")

    except Exception as e:
        print(f"Error initializing Breeze: {e}")
        self.breeze = None

def _fetch_spot_data(self):
    """Fetch spot data via Breeze API"""
    if self.breeze is None:
        # Fallback to mock
        return

    try:
        # Use Breeze historical API
        data = self.breeze.get_historical_data_v2(
            interval="1minute",
            from_date=self.config['from_date'],
            to_date=self.config['to_date'],
            stock_code="NIFTY",
            exchange_code="NSE",
            product_type="cash"
        )

        # Convert to DataFrame
        self.spot_data = pd.DataFrame(data)
        # ... process and cache ...

    except Exception as e:
        print(f"Error fetching spot data: {e}")
        # Fallback to mock
```

**Problems with Approach 2:**
- Very slow (API rate limits)
- Requires active session during entire backtest
- Can fail mid-backtest
- Not reproducible

---

## Recommended Implementation Plan

### Phase 1: Download Data (One-time)
```powershell
# Download 3 months of data
cd "c:\Users\priyank-PC\Desktop\option buying\breeze historical options"

& "C:\ProgramData\anaconda3\python.exe" build_db.py `
  --start 2024-01-01 `
  --end 2024-03-31 `
  --daily-csv NIFTY_Daily_2023_to_today.csv
```

### Phase 2: Update data_handler.py

I can create the enhanced version that:
1. Reads from your existing `breeze_nifty.db`
2. Falls back to daily CSV for spot data
3. Falls back to mock data if nothing available
4. Caches everything for speed

### Phase 3: Test with Real Data
```powershell
# Run backtest with real data
cd c:\Users\priyank-PC\Downloads\jules_session_6488856141378966563
& "C:\ProgramData\anaconda3\python.exe" -m backtesting.run
```

---

## What I've Built So Far

✅ **Complete backtest framework** with:
- Exit logic (loss, profit, expiry, circuit breakers)
- Cost modeling (STT, brokerage, fees, slippage)
- Margin tracking
- Detailed reporting

❌ **Missing: Real data integration**

The framework is **100% ready** for real data - we just need to update `data_handler.py` to read from your database instead of generating random numbers.

---

## Next Step: Should I Implement This?

I can create the enhanced `data_handler.py` that:
1. Reads from `breeze_nifty.db` (your existing database)
2. Uses `NIFTY_Daily_2023_to_today.csv` for spot data
3. Caches everything for fast repeated runs
4. Falls back gracefully if data is missing

**Would you like me to implement this now?**
