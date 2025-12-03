from datetime import date, timedelta

# A placeholder for Indian market holidays.
# In a real scenario, this would be populated with a list of holiday dates.
HOLIDAYS = [
    date(2022, 1, 26),
    date(2022, 3, 1),
    date(2022, 3, 18),
    date(2022, 4, 14),
    date(2022, 4, 15),
    date(2022, 5, 3),
    date(2022, 8, 9),
    date(2022, 8, 15),
    date(2022, 8, 31),
    date(2022, 10, 5),
    date(2022, 10, 24),
    date(2022, 10, 26),
    date(2022, 11, 8),
]

def get_weekly_expiry(trade_date):
    """
    Calculates the NIFTY weekly expiry date for a given trade date.

    Args:
        trade_date (date): The date of the trade.

    Returns:
        date: The NIFTY weekly expiry date.
    """
    if trade_date >= date(2025, 8, 28):
        # After August 28, 2025, expiry is on Tuesday
        days_to_tuesday = (1 - trade_date.weekday() + 7) % 7
        expiry_date = trade_date + timedelta(days=days_to_tuesday)
    else:
        # Before August 28, 2025, expiry is on Thursday
        days_to_thursday = (3 - trade_date.weekday() + 7) % 7
        expiry_date = trade_date + timedelta(days=days_to_thursday)

    # Adjust for holidays
    while expiry_date in HOLIDAYS or expiry_date.weekday() in [5, 6]:
        expiry_date -= timedelta(days=1)

    return expiry_date

def round_to_valid_strike(price):
    """
    Rounds a price to the nearest valid NIFTY strike price (multiple of 50).
    """
    return int(round(price / 50) * 50)
