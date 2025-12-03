# Targeted Data Download - Only What You Need!

## The Problem with Full Database

**build_db.py downloads ALL strikes:**
- ATM ± 10 strikes = ~20 strikes per day
- 20 strikes × 2 (CE/PE) = 40 contracts per day
- 20 days × 40 contracts = **800 contracts**
- Time: **30-60 minutes**

**But Survivor strategy only uses:**
- Base strangle: 2 strikes (1 CE, 1 PE)
- Survivor adjustments: ~4-6 nearby strikes
- Total: **~8-10 strikes per day**
- Time: **5-10 minutes** ⚡

---

## Solution: Targeted Download

### Use `download_survivor_data.py`

This script intelligently downloads only the strikes you'll actually trade:

```powershell
cd c:\Users\priyank-PC\Downloads\jules_session_6488856141378966563

# Download only needed strikes for January 2024
& "C:\ProgramData\anaconda3\python.exe" download_survivor_data.py `
  --start 2024-01-01 `
  --end 2024-01-31 `
  --daily-csv "c:\Users\priyank-PC\Desktop\option buying\breeze historical options\NIFTY_Daily_2023_to_today.csv"
```

### What It Does

For each day:
1. **Reads spot price** from daily CSV
2. **Calculates required strikes**:
   - Base strangle: spot ± 300
   - Nearby strikes for adjustments: ±150, ±200, ±250
3. **Downloads only those strikes**
4. **Saves to database**

### Example

**Day: 2024-01-03, Spot: 21,731**

**Full download (build_db.py):**
- Downloads: 21,250 to 22,250 (20 strikes)
- Contracts: 40 (20 CE + 20 PE)

**Targeted download:**
- Base: 21,450 PE, 22,050 CE
- Nearby: 21,350, 21,400, 21,500, 21,550 (PE side)
- Nearby: 22,000, 22,100, 22,150, 22,200 (CE side)
- **Total: ~10 strikes = 20 contracts**
- **50% less data!**

---

## Comparison

| Method | Strikes/Day | Contracts/Day | Time (20 days) |
|--------|-------------|---------------|----------------|
| **Full DB** | 20 | 40 | 30-60 min |
| **Targeted** | 8-10 | 16-20 | **5-10 min** ⚡ |

---

## Usage

### Quick Start (1 Week)

```powershell
cd c:\Users\priyank-PC\Downloads\jules_session_6488856141378966563

# Download just 1 week (2-3 minutes)
& "C:\ProgramData\anaconda3\python.exe" download_survivor_data.py `
  --start 2024-01-22 `
  --end 2024-01-26 `
  --daily-csv "c:\Users\priyank-PC\Desktop\option buying\breeze historical options\NIFTY_Daily_2023_to_today.csv"
```

### Full Month (10 minutes)

```powershell
# Download full January 2024
& "C:\ProgramData\anaconda3\python.exe" download_survivor_data.py `
  --start 2024-01-01 `
  --end 2024-01-31 `
  --daily-csv "c:\Users\priyank-PC\Desktop\option buying\breeze historical options\NIFTY_Daily_2023_to_today.csv"
```

### Multiple Months (30 minutes)

```powershell
# Download 3 months
& "C:\ProgramData\anaconda3\python.exe" download_survivor_data.py `
  --start 2023-10-01 `
  --end 2023-12-31 `
  --daily-csv "c:\Users\priyank-PC\Desktop\option buying\breeze historical options\NIFTY_Daily_2023_to_today.csv"
```

---

## Output Example

```
============================================================
SURVIVOR STRATEGY - TARGETED DATA DOWNLOAD
============================================================

Loading daily spot prices from NIFTY_Daily_2023_to_today.csv...
  Found 21 trading days

Logging into Breeze...
  [OK] Logged in
  Loaded 158 expiry dates

[1/21] Processing 2024-01-03 (spot: 21731)
  Expiry: 2024-01-04
  Strikes needed: 10 (21350 to 22150)
  Downloading from Breeze...
  Ingesting to database...
  [OK] Ingested 234 rows

[2/21] Processing 2024-01-04 (spot: 21453)
  Expiry: 2024-01-04
  Strikes needed: 10 (21050 to 21850)
  Downloading from Breeze...
  Ingesting to database...
  [OK] Ingested 228 rows

...

============================================================
DOWNLOAD COMPLETE
============================================================
Total days: 21
Total rows: 4,892
Database: sqlite:///breeze_nifty.db
============================================================
```

---

## How It Calculates Strikes

```python
# For spot = 21,731
atm = 21,750  # Rounded to nearest 50

# Base strangle
pe_strike = 21,750 - 300 = 21,450
ce_strike = 21,750 + 300 = 22,050

# Nearby strikes (for adjustments)
pe_nearby = [21,350, 21,400, 21,500, 21,550]
ce_nearby = [22,000, 22,100, 22,150, 22,200]

# Total strikes to download
strikes = [21,350, 21,400, 21,450, 21,500, 21,550,  # PE side
           22,000, 22,050, 22,100, 22,150, 22,200]  # CE side
```

---

## Customization

### More Strikes (Safer)

If you want more buffer strikes:

Edit `download_survivor_data.py`:
```python
# Line ~50
strikes = get_required_strikes_for_day(
    spot_price,
    symbol_gap=300,
    num_strikes=5  # Change from 3 to 5 for more strikes
)
```

### Different Symbol Gap

If your strategy uses different strike distances:

```python
strikes = get_required_strikes_for_day(
    spot_price,
    symbol_gap=400,  # Change from 300 to 400
    num_strikes=3
)
```

---

## After Download

### Verify Data

```powershell
cd "c:\Users\priyank-PC\Desktop\option buying\breeze historical options"

# Check what you downloaded
& "C:\ProgramData\anaconda3\python.exe" -c @"
import sqlite3
conn = sqlite3.connect('breeze_nifty.db')
cursor = conn.cursor()
cursor.execute('SELECT date(time), COUNT(*) FROM options_intraday GROUP BY date(time) ORDER BY date(time)')
for row in cursor.fetchall():
    print(f'{row[0]}: {row[1]} rows')
conn.close()
"@
```

### Run Backtest

```powershell
cd c:\Users\priyank-PC\Downloads\jules_session_6488856141378966563

# Make sure config.yml matches your downloaded dates
# from_date: '2024-01-01'
# to_date: '2024-01-31'

# Clear cache
Remove-Item backtesting\data\*.csv -ErrorAction SilentlyContinue

# Run backtest with real data!
& "C:\ProgramData\anaconda3\python.exe" -m backtesting.run
```

---

## Troubleshooting

### "No module named 'build_db'"

**Problem:** Script can't find build_db.py

**Solution:** Make sure the path is correct:
```python
# Line 10 in download_survivor_data.py
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "Desktop" / "option buying" / "breeze historical options"))
```

### "Rate limit exceeded"

**Problem:** Too many API calls

**Solution:** The script already has rate limiting (1 second between days). If still hitting limits, increase:
```python
# Line ~95
time.sleep(2)  # Change from 1 to 2 seconds
```

### "Missing strikes during backtest"

**Problem:** Strategy tried to trade a strike you didn't download

**Solution:** Increase `num_strikes` parameter:
```python
num_strikes=5  # Download more nearby strikes
```

---

## Summary

✅ **50% faster** - Only downloads needed strikes
✅ **50% less data** - Smaller database
✅ **Same accuracy** - Has all strikes you'll trade
✅ **Easy to use** - One command

**Use this instead of build_db.py for Survivor strategy backtests!**
