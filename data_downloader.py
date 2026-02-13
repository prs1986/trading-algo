import sqlite3
from breeze_connect import BreezeConnect
from datetime import datetime, timedelta
import pandas as pd
import requests
import calendar

def get_nifty50_constituents():
    """
    Fetches the list of NIFTY 50 constituents from the NSE website.
    """
    url = "https://www.nseindia.com/api/corporates-corporateActions"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    response = requests.get(url, headers=headers)
    data = response.json()
    return [item['symbol'] for item in data['rows']]

def get_ltp(breeze: BreezeConnect, stock_code: str, exchange_code: str):
    """
    Gets the Last Traded Price (LTP) for a given stock.
    """
    data = breeze.get_quotes(stock_code=stock_code, exchange_code=exchange_code, product_type="cash")
    if data['Status'] == 200 and data['Success']:
        return data['Success'][0]['ltp']
    return None

def get_futures_expiry(year, month):
    """
    Calculates the last Thursday of the month for futures expiry.
    """
    last_day = calendar.monthrange(year, month)[1]
    last_thursday = None
    for day in range(last_day, 0, -1):
        if calendar.weekday(year, month, day) == calendar.THURSDAY:
            last_thursday = day
            break
    return datetime(year, month, last_thursday).strftime("%Y-%m-%d")

async def download_data(breeze: BreezeConnect, from_date: str, to_date: str, security_type: str, progress_callback, **kwargs):
    """
    Downloads historical data from the Breeze API and saves it to a SQLite database.
    """
    await progress_callback("Starting download...", 0)

    conn = sqlite3.connect('breeze_nifty.db')
    c = conn.cursor()

    total_symbols = 0
    downloaded_symbols = 0

    if security_type == "equity":
        c.execute('''
            CREATE TABLE IF NOT EXISTS equity_intraday (
                symbol TEXT,
                time TIMESTAMP,
                open REAL,
                high REAL,
                low REAL,
                close REAL,
                volume INTEGER
            )
        ''')

        if kwargs.get("equity_universe") == "nifty50":
            symbols = get_nifty50_constituents()
        else:
            symbols = [kwargs.get("equity_universe")]

        total_symbols = len(symbols)

        for symbol in symbols:
            await progress_callback(f"Downloading data for {symbol}", int((downloaded_symbols / total_symbols) * 100))
            data = breeze.get_historical_data_v2(
                interval="1minute",
                from_date=f"{from_date}T09:15:00.000Z",
                to_date=f"{to_date}T15:30:00.000Z",
                stock_code=symbol,
                exchange_code="NSE",
                product_type="cash"
            )

            if data['Status'] == 200 and data['Success']:
                for row in data['Success']:
                    c.execute(
                        "INSERT INTO equity_intraday VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (symbol, row['datetime'], row['open'], row['high'], row['low'], row['close'], row['volume'])
                    )
                conn.commit()
            downloaded_symbols += 1

    elif security_type == "options":
        c.execute('''
            CREATE TABLE IF NOT EXISTS options_intraday (
                symbol TEXT,
                time TIMESTAMP,
                open REAL,
                high REAL,
                low REAL,
                close REAL,
                volume INTEGER
            )
        ''')

        underlying = kwargs.get("options_underlying")
        ltp = get_ltp(breeze, underlying, "NSE")

        if ltp:
            atm_strike = round(ltp / 50) * 50
            strikes = []

            if kwargs.get("options_atm"):
                strikes.append(atm_strike)

            for i in range(1, kwargs.get("options_otm", 0) + 1):
                strikes.append(atm_strike + i * 50)
                strikes.append(atm_strike - i * 50)

            for i in range(1, kwargs.get("options_itm", 0) + 1):
                strikes.append(atm_strike - i * 50)
                strikes.append(atm_strike + i * 50)

            strikes = sorted(list(set(strikes)))
            total_symbols = len(strikes) * 2

            expiry_date = (datetime.strptime(from_date, "%Y-%m-%d") + timedelta(days=(3 - datetime.strptime(from_date, "%Y-%m-%d").weekday() + 7) % 7)).strftime("%Y-%m-%d")

            for strike in strikes:
                for right in ["call", "put"]:
                    symbol = f"{underlying}_{expiry_date}_{strike}_{right.upper()}"
                    await progress_callback(f"Downloading data for {symbol}", int((downloaded_symbols / total_symbols) * 100))

                    data = breeze.get_historical_data_v2(
                        interval="1minute",
                        from_date=f"{from_date}T09:15:00.000Z",
                        to_date=f"{to_date}T15:30:00.000Z",
                        stock_code=underlying,
                        exchange_code="NFO",
                        product_type="options",
                        expiry_date=f"{expiry_date}T07:00:00.000Z",
                        right=right,
                        strike_price=str(strike)
                    )

                    if data['Status'] == 200 and data['Success']:
                        for row in data['Success']:
                            c.execute(
                                "INSERT INTO options_intraday VALUES (?, ?, ?, ?, ?, ?, ?)",
                                (symbol, row['datetime'], row['open'], row['high'], row['low'], row['close'], row['volume'])
                            )
                        conn.commit()
                    downloaded_symbols += 1

    elif security_type == "futures":
        c.execute('''
            CREATE TABLE IF NOT EXISTS futures_intraday (
                symbol TEXT,
                time TIMESTAMP,
                open REAL,
                high REAL,
                low REAL,
                close REAL,
                volume INTEGER
            )
        ''')

        underlying = kwargs.get("futures_underlying")

        from_date_obj = datetime.strptime(from_date, "%Y-%m-%d")
        year = from_date_obj.year
        month = from_date_obj.month

        if kwargs.get("futures_expiry") == "next":
            if month == 12:
                month = 1
                year += 1
            else:
                month += 1

        expiry_date = get_futures_expiry(year, month)

        symbol = f"{underlying}_{expiry_date}"
        await progress_callback(f"Downloading data for {symbol}", 0)

        data = breeze.get_historical_data_v2(
            interval="1minute",
            from_date=f"{from_date}T09:15:00.000Z",
            to_date=f"{to_date}T15:30:00.000Z",
            stock_code=underlying,
            exchange_code="NFO",
            product_type="futures",
            expiry_date=f"{expiry_date}T07:00:00.000Z"
        )

        if data['Status'] == 200 and data['Success']:
            for row in data['Success']:
                c.execute(
                    "INSERT INTO futures_intraday VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (symbol, row['datetime'], row['open'], row['high'], row['low'], row['close'], row['volume'])
                )
            conn.commit()
        await progress_callback(f"Downloaded data for {symbol}", 100)

    conn.close()

    await progress_callback("Data download complete.", 100)
