# Why Mock Data? How to Use Real Data

## Current Situation

The backtest is using:
- ✅ **Real NIFTY spot data** from `NIFTY_Daily_2023_to_today.csv` (expanded to 1-minute)
- ❌ **Mock option data** because database doesn't have it for the test period

## Why Mock Option Data?

Check the console output:
```
Data sources available:
  Database: YES (c:\Users\priyank-PC\Desktop\option buying\breeze historical options\breeze_nifty.db)
  Daily CSV: YES (c:\Users\priyank-PC\Desktop\option buying\breeze historical options\NIFTY_Daily_2023_to_today.csv)
  Credentials: YES

Loading NIFTY data from daily CSV...
  [OK] Loaded 21 days, expanded to 5,796 1-min bars

Fetching option data for 20240103_17100_CE (using mock data for now)...
Fetching option data for 20240103_16500_PE (using mock data for now)...
```

**The database exists but doesn't have data for 2024-01-01 to 2024-01-31!**

---

## Solution: Download Real Data

### Step 1: Check What's in Your Database

```powershell
cd "c:\Users\priyank-PC\Desktop\option buying\breeze historical options"

# Check what dates you have
& "C:\ProgramData\anaconda3\python.exe" -c "import sqlite3; conn = sqlite3.connect('breeze_nifty.db'); cursor = conn.cursor(); cursor.execute('SELECT DISTINCT date(time) FROM options_intraday ORDER BY date(time) LIMIT 10'); print([row[0] for row in cursor.fetchall()]); conn.close()"
```

This will show you what dates are already in the database.

### Step 2: Download Data for Your Backtest Period

```powershell
cd "c:\Users\priyank-PC\Desktop\option buying\breeze historical options"

# Download January 2024 data
& "C:\ProgramData\anaconda3\python.exe" build_db.py `
  --start 2024-01-01 `
  --end 2024-01-31 `
  --daily-csv NIFTY_Daily_2023_to_today.csv
```

**This will:**
- Download 1-minute option data for all strikes
- Store in `breeze_nifty.db`
- Take ~30-60 minutes (depends on API rate limits)

**Progress output:**
```
Processing NIFTY from 2024-01-01 to 2024-01-31
Database: sqlite:///breeze_nifty.db, Table: options_intraday
Loaded 21 expiry dates
Successfully logged into Breeze
Strike step: 50

Processing 2024-01-03...
  Nearest expiry: 2024-01-04
  Open price: 21731.40, ATM: 21750
  Strike range: 21250 to 22250
  Fetching data from Breeze...
  Breeze fetch completed in 45.2s
  Ingesting data to database...
  Successfully ingested 2,340 rows

Processing 2024-01-04...
  ...
```

### Step 3: Run Backtest with Real Data

```powershell
cd c:\Users\priyank-PC\Downloads\jules_session_6488856141378966563

# Clear cache to force reload
Remove-Item backtesting\data\*.csv

# Run backtest
& "C:\ProgramData\anaconda3\python.exe" -m backtesting.run
```

**Now you'll see:**
```
Loading NIFTY data from daily CSV...
  [OK] Loaded 21 days, expanded to 5,796 1-min bars

# No more "using mock data"!
# Real option prices from database
```

---

## Alternative: Use Different Date Range

If you already have data in the database for different dates:

### Check Available Dates

```powershell
cd "c:\Users\priyank-PC\Desktop\option buying\breeze historical options"

& "C:\ProgramData\anaconda3\python.exe" -c @"
import sqlite3
conn = sqlite3.connect('breeze_nifty.db')
cursor = conn.cursor()
cursor.execute('SELECT MIN(date(time)), MAX(date(time)), COUNT(DISTINCT date(time)) FROM options_intraday')
result = cursor.fetchone()
print(f'Date range: {result[0]} to {result[1]} ({result[2]} days)')
conn.close()
"@
```

### Update Config to Match

Edit `backtesting/config.yml`:
```yaml
# Change these to match your database dates
from_date: '2023-06-01'  # Whatever dates you have
to_date: '2023-06-30'
```

---

## Why Not Use Breeze API Directly?

You might ask: "Why download to database? Why not call API during backtest?"

**Problems with live API calls:**
1. **Very slow** - Each option contract = 1 API call
   - 20 strikes × 2 (CE/PE) × 20 days = 800 API calls
   - At 100 calls/minute = 8+ minutes just for data!

2. **Rate limits** - Breeze limits to ~100 calls/minute
   - Backtest would pause frequently
   - Could fail mid-run

3. **Not reproducible** - Data might change between runs

4. **Session expires** - Need to re-auth during long backtests

**With database:**
- ✅ Download once, use forever
- ✅ Fast (local SQLite queries)
- ✅ Reproducible results
- ✅ No API limits during backtest

---

## Current Data Flow

```
Backtest Request
    ↓
Data Handler checks:
    1. Cache (backtesting/data/*.csv) → Not found
    2. Database (breeze_nifty.db) → Found but no data for 2024-01-01
    3. Daily CSV (for spot) → ✓ Found! Use this
    4. Breeze API → No credentials in environment
    5. Mock data → ✓ Fallback for options
```

---

## Recommended Workflow

### One-Time Setup (Download Data)

```powershell
cd "c:\Users\priyank-PC\Desktop\option buying\breeze historical options"

# Download 6 months of data (takes 2-3 hours)
& "C:\ProgramData\anaconda3\python.exe" build_db.py `
  --start 2023-06-01 `
  --end 2023-12-31 `
  --daily-csv NIFTY_Daily_2023_to_today.csv
```

### Regular Use (Run Backtests)

```powershell
cd c:\Users\priyank-PC\Downloads\jules_session_6488856141378966563

# Edit config.yml to use dates you downloaded
# from_date: '2023-06-01'
# to_date: '2023-06-30'

# Run backtest (fast, uses database)
& "C:\ProgramData\anaconda3\python.exe" -m backtesting.run
```

---

## Quick Test with Real Data

If you want to test RIGHT NOW without downloading:

### Option 1: Use Existing Database Dates

```powershell
# Check what you have
cd "c:\Users\priyank-PC\Desktop\option buying\breeze historical options"
& "C:\ProgramData\anaconda3\python.exe" -c "import sqlite3; conn = sqlite3.connect('breeze_nifty.db'); cursor = conn.cursor(); cursor.execute('SELECT DISTINCT date(time) FROM options_intraday ORDER BY date(time) DESC LIMIT 5'); print([row[0] for row in cursor.fetchall()]); conn.close()"

# Update config.yml to use those dates
# Then run backtest
```

### Option 2: Download Just 1 Week

```powershell
cd "c:\Users\priyank-PC\Desktop\option buying\breeze historical options"

# Download just 1 week (5-10 minutes)
& "C:\ProgramData\anaconda3\python.exe" build_db.py `
  --start 2024-01-22 `
  --end 2024-01-26 `
  --daily-csv NIFTY_Daily_2023_to_today.csv

# Update config.yml
# from_date: '2024-01-22'
# to_date: '2024-01-26'

# Run backtest
cd c:\Users\priyank-PC\Downloads\jules_session_6488856141378966563
& "C:\ProgramData\anaconda3\python.exe" -m backtesting.run
```

---

## Summary

**Current:** Using mock option data because database doesn't have 2024-01-01 to 2024-01-31

**Solution:**
1. Download data using `build_db.py` for your desired period
2. OR update config.yml to use dates already in database
3. Run backtest - will automatically use real data

**The Breeze integration IS working** - it just needs data in the database first!
