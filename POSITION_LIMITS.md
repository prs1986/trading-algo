# Position Limits Configuration

## What Changed

### Before (Unlimited Positions)
```yaml
pe_qty: 4     # 4 lots per trade
ce_qty: 4     # Could create unlimited positions!
```

**Problem:** Could create 10, 20, 100+ positions if triggers kept firing

---

### After (Position Limits)
```yaml
pe_qty: 1                   # 1 lot per position
ce_qty: 1                   # 1 lot per position
max_pe_positions: 4         # Maximum 4 PE positions
max_ce_positions: 4         # Maximum 4 CE positions
```

**Behavior:**
- Maximum 4 separate PE positions at any time
- Maximum 4 separate CE positions at any time
- Each position is 1 lot (50 units)
- Total max exposure: 4 PE + 4 CE = 8 positions = 400 units

---

## How It Works

### Position Counting

Before each new sell, the strategy counts existing positions:

```python
def _count_positions(option_type):
    """Count how many PE or CE positions are open"""
    count = 0
    for symbol, position in positions.items():
        if position['quantity'] != 0 and symbol.endswith(f"_{option_type}"):
            count += 1
    return count
```

### Position Limit Check

```python
# Before selling PE
current_pe_positions = _count_positions('PE')
if current_pe_positions >= max_pe_positions:
    print("PE sell skipped - max positions reached")
    return  # Don't sell

# If limit not reached, proceed with sell
sell_PE()
```

---

## Example Scenario

### Week 1: Uptrend

**Initial:**
- Base strangle: 1 CE + 1 PE

**NIFTY moves up 30 points:**
- Trigger 1: Sell PE #2 ✓ (2/4 positions)

**NIFTY moves up another 30 points:**
- Trigger 2: Sell PE #3 ✓ (3/4 positions)

**NIFTY moves up another 30 points:**
- Trigger 3: Sell PE #4 ✓ (4/4 positions)

**NIFTY moves up another 30 points:**
- Trigger 4: **SKIPPED** - Max PE positions reached (4/4)

**Console output:**
```
2022-01-19 10:00:00: Survivor PE sell at strike 16700 (spot: 17031) [Position 2/4]
2022-01-19 10:30:00: Survivor PE sell at strike 16700 (spot: 17061) [Position 3/4]
2022-01-19 11:00:00: Survivor PE sell at strike 16700 (spot: 17091) [Position 4/4]
2022-01-19 11:30:00: PE sell skipped - max positions reached (4/4)
```

---

## Configuration Options

### Conservative (Fewer Positions)
```yaml
max_pe_positions: 2
max_ce_positions: 2
```
- Less capital required
- Lower risk
- Fewer adjustments

### Moderate (Default)
```yaml
max_pe_positions: 4
max_ce_positions: 4
```
- Balanced approach
- Allows multiple adjustments
- Manageable risk

### Aggressive (More Positions)
```yaml
max_pe_positions: 8
max_ce_positions: 8
```
- More adjustments allowed
- Higher capital requirement
- More complex to manage

---

## Position Sizing

### Option 1: Fixed Lot Size (Current)
```yaml
pe_qty: 1
ce_qty: 1
max_pe_positions: 4
```
**Total max:** 4 × 1 lot = 4 lots = 200 units per side

### Option 2: Larger Lots, Fewer Positions
```yaml
pe_qty: 2
ce_qty: 2
max_pe_positions: 2
```
**Total max:** 2 × 2 lots = 4 lots = 200 units per side (same exposure!)

### Option 3: Asymmetric
```yaml
pe_qty: 1
ce_qty: 1
max_pe_positions: 6   # More upside adjustments
max_ce_positions: 2   # Fewer downside adjustments
```

---

## Margin Impact

### With Position Limits (4 positions)
- Max PE positions: 4 × 1 lot = 4 lots
- Max CE positions: 4 × 1 lot = 4 lots
- **Total max:** 8 lots = 400 units

**Approximate margin:**
- SPAN: ~12% of notional per lot
- Exposure: ~3% additional
- **Total:** ~15% × (NIFTY × 50 × 8 lots)
- At NIFTY 17000: ~₹10.2 lakhs

### Without Limits (Unlimited)
- Could easily reach 20+ positions
- **Margin:** ₹50+ lakhs
- Risk of margin call!

---

## Exit Behavior

Position limits only apply to **new sells**. Exits work independently:

1. **Loss exits:** Close positions exceeding loss threshold
2. **Profit exits:** Close positions with sufficient profit
3. **Expiry exits:** Close all positions at expiry

After exits free up slots, new positions can be created.

**Example:**
```
10:00: 4/4 PE positions (limit reached)
10:30: Loss exit closes 1 PE → 3/4 positions
11:00: New trigger → Sell PE #4 ✓ (4/4 again)
```

---

## Verification

Check console output for position tracking:

```
2022-01-19 10:00:00: Survivor PE sell at strike 16700 [Position 2/4]
                                                        ^^^^^^^^^^^^
                                                        Shows current/max
```

And for limit hits:

```
2022-01-19 11:30:00: PE sell skipped - max positions reached (4/4)
```

---

## Summary

✅ **Position limits prevent over-trading**
✅ **Caps maximum exposure**
✅ **Reduces margin requirements**
✅ **Makes strategy more manageable**

**Current config:**
- 1 lot per position
- Max 4 PE positions
- Max 4 CE positions
- Total max: 8 positions = 400 units
