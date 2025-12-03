# How to Run the Survivor Strategy Backtest

## Quick Start (With Mock Data)

The easiest way to test the backtest is with the built-in mock data:

```bash
# Navigate to the project directory
cd c:\Users\priyank-PC\Downloads\jules_session_6488856141378966563

# Run the backtest
python -m backtesting.run
```

That's it! The backtest will:
1. Load configuration from `backtesting/config.yml`
2. Generate mock data for the date range
3. Run the Survivor strategy
4. Save results to `backtesting/reports/`
5. Print a summary

---

## Expected Output

```
============================================================
SURVIVOR STRATEGY BACKTEST
============================================================

[1/6] Loading configuration...
  Period: 2024-01-01 to 2024-01-31
  Initial capital: ₹1,000,000
  Active days: [0, 1, 2]

[2/6] Initializing components...
  ✓ Data handler, broker, and strategy initialized

[3/6] Loading spot data...
  ✓ Loaded 8,000+ bars

[4/6] Running backtest simulation...
  Progress: 10% (800/8000 bars)
  Progress: 20% (1600/8000 bars)
  ...
  ✓ Backtest simulation complete

[5/6] Saving detailed results...
  ✓ Trade log saved: backtesting/reports/trade_log.csv (45 trades)
  ✓ Margin usage saved: backtesting/reports/margin_usage.csv
  ✓ P&L history saved: backtesting/reports/pnl_history.csv

[6/6] Generating performance report...

============================================================
BACKTEST SUMMARY
============================================================
Total trades: 45
Total costs: ₹1,287.00
  - Brokerage: ₹900.00
  - STT: ₹225.00
  - Other: ₹162.00

Exit breakdown:
  - Expiry exit at 15:25:00: 12
  - Loss exit: 30% (threshold: 30%, multi-day): 3
  - Profit exit: premium ₹18 (threshold: ₹20), profit: 65%: 8

Final capital: ₹1,045,230.00
Total P&L: ₹45,230.00 (+4.52%)
Peak margin: ₹245,000.00

============================================================
Results saved in backtesting/reports/
============================================================
```

---

## Running with Real Data

### Step 1: Download Historical Data

First, download real NIFTY data using the existing `build_db.py`:

```bash
# Navigate to the breeze historical options directory
cd "c:\Users\priyank-PC\Desktop\option buying\breeze historical options"

# Download data for a specific period
python build_db.py --start 2024-01-01 --end 2024-01-31 --daily-csv NIFTY_Daily_2023_to_today.csv
```

This will:
- Download 1-minute option data for all strikes
- Store in SQLite database `breeze_nifty.db`
- Use the daily CSV to determine ATM strikes

### Step 2: Update Data Handler

Modify `backtesting/data_handler.py` to read from the database instead of generating mock data.

**Replace the `_fetch_spot_data` method**:

```python
def _fetch_spot_data(self):
    """
    Fetches NIFTY 50 spot data from the database.
    """
    cache_path = os.path.join('backtesting/data', 'spot_data.csv')

    # Try to load from cache first
    if os.path.exists(cache_path):
        print("Loading spot data from cache...")
        self.spot_data = pd.read_csv(cache_path, index_col='datetime', parse_dates=True)
        return

    # Load from database
    db_path = '../../breeze historical options/breeze_nifty.db'
    if os.path.exists(db_path):
        print(f"Loading spot data from database: {db_path}")
        import sqlite3
        conn = sqlite3.connect(db_path)

        # Query spot data (you may need to adjust based on your DB schema)
        query = """
        SELECT datetime, open, high, low, close, volume
        FROM nifty_spot
        WHERE datetime BETWEEN ? AND ?
        ORDER BY datetime
        """

        self.spot_data = pd.read_sql_query(
            query,
            conn,
            params=(self.config['from_date'], self.config['to_date']),
            index_col='datetime',
            parse_dates=['datetime']
        )
        conn.close()

        # Cache for next time
        os.makedirs('backtesting/data', exist_ok=True)
        self.spot_data.to_csv(cache_path)
        print(f"Cached {len(self.spot_data)} bars to {cache_path}")
    else:
        print("Database not found, using mock data...")
        # Fall back to mock data generation
        # ... existing mock data code ...
```

### Step 3: Run the Backtest

```bash
cd c:\Users\priyank-PC\Downloads\jules_session_6488856141378966563
python -m backtesting.run
```

---

## Analyzing Results

After running, check these files in `backtesting/reports/`:

### 1. Trade Log (`trade_log.csv`)

Contains every trade with full details:

| Column | Description |
|--------|-------------|
| `timestamp` | When the trade was executed |
| `symbol` | Option symbol (e.g., NIFTY_20240125_24500_PE) |
| `quantity` | Number of lots (negative = short) |
| `price` | Execution price |
| `contract_value` | Total value of the contract |
| `brokerage` | Brokerage charged |
| `stt` | Securities Transaction Tax |
| `exchange_fee` | Exchange + SEBI fees |
| `gst` | GST on fees |
| `slippage` | Slippage cost |
| `total_cost` | Sum of all costs |
| `realized_pnl` | P&L realized on this trade |
| `reason` | Why the trade was made |
| `cash_after` | Cash balance after trade |

**Example Analysis**:
```python
import pandas as pd

# Load trade log
trades = pd.read_csv('backtesting/reports/trade_log.csv')

# Analyze exits
exits = trades[trades['reason'].str.contains('exit', case=False)]
print(exits['reason'].value_counts())

# Total costs breakdown
print(f"Total brokerage: ₹{trades['brokerage'].sum():,.2f}")
print(f"Total STT: ₹{trades['stt'].sum():,.2f}")
print(f"Total costs: ₹{trades['total_cost'].sum():,.2f}")

# Winning vs losing trades
winning = trades[trades['realized_pnl'] > 0]
losing = trades[trades['realized_pnl'] < 0]
print(f"Win rate: {len(winning) / len(trades) * 100:.1f}%")
```

### 2. P&L History (`pnl_history.csv`)

Mark-to-market P&L at every timestamp:

```python
import pandas as pd
import matplotlib.pyplot as plt

# Load P&L
pnl = pd.read_csv('backtesting/reports/pnl_history.csv', parse_dates=['timestamp'])

# Plot equity curve
plt.figure(figsize=(12, 6))
plt.plot(pnl['timestamp'], pnl['pnl'])
plt.title('Equity Curve')
plt.xlabel('Date')
plt.ylabel('P&L (₹)')
plt.grid(True)
plt.show()
```

### 3. Margin Usage (`margin_usage.csv`)

SPAN + exposure margin at every timestamp:

```python
import pandas as pd

# Load margin data
margin = pd.read_csv('backtesting/reports/margin_usage.csv', parse_dates=['timestamp'])

# Peak margin
peak = margin['total_margin'].max()
print(f"Peak margin required: ₹{peak:,.2f}")

# Average margin
avg = margin['total_margin'].mean()
print(f"Average margin: ₹{avg:,.2f}")

# Plot margin usage
import matplotlib.pyplot as plt
plt.figure(figsize=(12, 6))
plt.plot(margin.index, margin['total_margin'])
plt.title('Margin Usage Over Time')
plt.ylabel('Margin (₹)')
plt.grid(True)
plt.show()
```

### 4. Performance Summary (`performance_summary.csv`)

High-level metrics from `PerformanceReporter`:
- CAGR
- Sharpe ratio
- Maximum drawdown
- Win/loss ratio

---

## Configuration Options

Edit `backtesting/config.yml` to customize:

### Test Different Parameters

```yaml
# Try tighter gaps
pe_gap: 20  # instead of 30
ce_gap: 20

# Try different strike distances
pe_symbol_gap: 250  # instead of 300
ce_symbol_gap: 250

# Try different reset gaps
pe_reset_gap: 60  # instead of 90
ce_reset_gap: 60
```

### Test Different Exit Thresholds

```yaml
# More aggressive loss exits
loss_threshold_same_day: 0.40  # 40% instead of 50%
loss_threshold_multi_day: 0.25  # 25% instead of 30%

# Different profit targets
profit_threshold_premium: 15  # ₹15 instead of ₹20
```

### Test Different Cost Assumptions

```yaml
# Zero brokerage (discount broker)
brokerage_per_order: 0

# Higher slippage
slippage_bps: 10  # 10 bps instead of 5
```

---

## Troubleshooting

### Issue: "No module named 'backtesting'"

**Solution**: Make sure you're in the correct directory and Python can find the module:

```bash
cd c:\Users\priyank-PC\Downloads\jules_session_6488856141378966563
python -m backtesting.run
```

### Issue: "No trades executed"

**Possible causes**:
1. **Date range too short**: Increase the date range in config.yml
2. **Boundaries not crossed**: The strategy only trades when NIFTY crosses pe_start/ce_start
3. **Circuit breaker triggered**: Check if daily loss limit was hit

**Solution**: Check the console output for strategy messages

### Issue: Mock data not realistic

**Solution**: Download real data using `build_db.py` and update `data_handler.py` as shown above

### Issue: Backtest runs slowly

**Possible causes**:
1. Too many bars (1-minute data for long periods)
2. Database queries not optimized

**Solutions**:
- Start with a shorter period (1 week)
- Add progress indicators (already included in enhanced run.py)
- Consider using daily data for initial testing

---

## Next Steps

1. **Run with mock data** to verify everything works
2. **Download real data** for a small period (1 week)
3. **Test with real data** and verify trades make sense
4. **Analyze results** using the CSV files
5. **Optimize parameters** by running multiple backtests
6. **Implement auto-buy variant** for comparison

---

## Advanced: Parameter Sweep

To test multiple parameter combinations:

```python
# Create sweep.py
import itertools
from backtesting.run import run_backtest
import yaml

# Parameter grid
param_grid = {
    'pe_gap': [15, 20, 30],
    'ce_gap': [15, 20, 30],
    'pe_reset_gap': [60, 90, 120],
}

# Generate all combinations
keys = param_grid.keys()
values = param_grid.values()
combinations = list(itertools.product(*values))

results = []

for combo in combinations:
    # Update config
    config = yaml.safe_load(open('backtesting/config.yml'))
    for key, value in zip(keys, combo):
        config[key] = value

    # Save temp config
    with open('backtesting/config_temp.yml', 'w') as f:
        yaml.dump(config, f)

    # Run backtest
    # ... (modify run_backtest to accept config path)

    # Store results
    results.append({
        'params': dict(zip(keys, combo)),
        'pnl': final_pnl,
        'sharpe': sharpe_ratio,
        # ... other metrics
    })

# Analyze best parameters
import pandas as pd
results_df = pd.DataFrame(results)
best = results_df.nlargest(10, 'sharpe')
print(best)
```

---

## Questions?

If you encounter issues:
1. Check the console output for error messages
2. Verify config.yml has all required parameters
3. Check that all files are in the correct locations
4. Review the trade_log.csv to see what trades were executed
