# Dynamic Survivor Boundaries - Configuration Guide

## Problem with Static Boundaries

The original config had:
```yaml
pe_start: 24800  # Resistance level
ce_start: 24200  # Support level
```

**Issues:**
- ❌ Hardcoded for NIFTY @ 24500 level
- ❌ Doesn't work for historical data (e.g., 2022 when NIFTY was ~17000)
- ❌ Needs manual adjustment for different market levels
- ❌ Not suitable for long backtests across different regimes

---

## New Dynamic Boundaries ✅

### Option 1: Always Active (Recommended for Backtesting)

```yaml
pe_start: null                     # null = always active
ce_start: null                     # null = always active
pe_start_offset: 0                 # No offset
ce_start_offset: 0                 # No offset
```

**Behavior:**
- Survivor triggers work at **any** NIFTY level
- PE sells trigger on uptrends from current spot
- CE sells trigger on downtrends from current spot
- Perfect for backtesting across different time periods

**Example:**
- NIFTY @ 17000: Triggers work immediately
- NIFTY @ 24000: Triggers work immediately
- NIFTY @ 30000: Triggers work immediately

---

### Option 2: Dynamic with Offset

```yaml
pe_start: null
ce_start: null
pe_start_offset: 200               # Resistance = spot + 200
ce_start_offset: -200              # Support = spot - 200
```

**Behavior:**
- PE sells only when NIFTY crosses **spot + 200**
- CE sells only when NIFTY crosses **spot - 200**
- Creates a "dead zone" around current spot
- Boundaries move with the market

**Example:**
- NIFTY @ 17000:
  - PE boundary: 17200 (sell PEs only above 17200)
  - CE boundary: 16800 (sell CEs only below 16800)
- NIFTY @ 24000:
  - PE boundary: 24200
  - CE boundary: 23800

---

### Option 3: Static Absolute Levels (Original)

```yaml
pe_start: 24800                    # Fixed resistance
ce_start: 24200                    # Fixed support
pe_start_offset: 0                 # Ignored when pe_start is set
ce_start_offset: 0                 # Ignored when ce_start is set
```

**Behavior:**
- PE sells only when NIFTY > 24800
- CE sells only when NIFTY < 24200
- Only works for specific market levels
- **Not recommended** for backtesting

**Use case:**
- Live trading with known support/resistance
- Short-term backtests at current levels
- Testing specific scenarios

---

## How It Works

### Initialization (Base Strangle Setup)

When the strategy starts each week:

```python
# If pe_start is null
if pe_start is None:
    pe_boundary = spot_price + pe_start_offset
else:
    pe_boundary = pe_start

# Example with null + offset 200:
# spot = 17000 → pe_boundary = 17200
```

### During Trading

Every bar, the strategy checks:

```python
# Uptrend (PE sells)
if spot_price > pe_boundary:
    if spot_price > last_trigger + pe_gap:
        sell_PE()

# Downtrend (CE sells)
if spot_price < ce_boundary:
    if spot_price < last_trigger - ce_gap:
        sell_CE()
```

---

## Recommended Configurations

### For Backtesting (2-3 years)

```yaml
# Always active - works across all market levels
pe_start: null
ce_start: null
pe_start_offset: 0
ce_start_offset: 0
```

**Why:**
- Works with NIFTY at 15000, 20000, 25000, etc.
- No manual adjustment needed
- Tests pure Survivor logic

---

### For Range-Bound Strategy

```yaml
# Only trade when NIFTY moves ±300 points
pe_start: null
ce_start: null
pe_start_offset: 300
ce_start_offset: -300
```

**Why:**
- Creates 600-point dead zone
- Reduces whipsaws in choppy markets
- Survivor only activates on strong moves

---

### For Breakout Strategy

```yaml
# Wait for breakout above/below key levels
pe_start: 24800                    # Known resistance
ce_start: 24200                    # Known support
```

**Why:**
- Tests specific support/resistance levels
- Useful for short-term tactical backtests
- Requires updating for different periods

---

## Testing Different Configurations

### Test 1: Pure Survivor (Always Active)
```yaml
pe_start: null
ce_start: null
pe_start_offset: 0
ce_start_offset: 0
```
**Expected:** Most trades, tests core logic

### Test 2: With Dead Zone
```yaml
pe_start: null
ce_start: null
pe_start_offset: 200
ce_start_offset: -200
```
**Expected:** Fewer trades, less whipsaw

### Test 3: Asymmetric
```yaml
pe_start: null
ce_start: null
pe_start_offset: 300   # Harder to trigger upside
ce_start_offset: -100  # Easier to trigger downside
```
**Expected:** More CE sells than PE sells

---

## Migration Guide

### Old Config (Static)
```yaml
pe_start: 24800
ce_start: 24200
```

### New Config (Dynamic)
```yaml
pe_start: null
ce_start: null
pe_start_offset: 0
ce_start_offset: 0
```

**No other changes needed!** The strategy automatically handles both.

---

## Verification

After running backtest, check console output:

```
2022-01-19 09:15:00: Initiating base strangle at spot 17093, expiry 2022-01-20
  PE boundary: 17093, CE boundary: 17093
```

**With null + offset 0:**
- Boundaries = spot price
- Always active

**With null + offset 200/-200:**
- PE boundary: 17293
- CE boundary: 16893

**With static 24800/24200:**
- PE boundary: 24800
- CE boundary: 24200
- (Won't trigger at 17000 level!)

---

## Summary

✅ **Use `null` for dynamic boundaries**
✅ **Use `offset` to create dead zones**
✅ **Use static values only for specific levels**

The default config now uses **null** (always active) which works for any NIFTY level and any time period!
