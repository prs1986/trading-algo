"""
Download NIFTY spot and option data for Survivor strategy backtest.

This script downloads:
1. NIFTY spot data (1-minute bars) from Breeze API
2. Targeted option strikes based on the downloaded spot prices

Usage:
    python download_survivor_data.py --start 2024-07-01 --end 2024-07-31
"""

import sys
import yaml
import json
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict
import tempfile
import time
import os
import sqlite3

# Import from current directory
from icicilogin import BreezeLogin
from breeze_connect import BreezeConnect


def load_creds() -> Dict[str, str]:
    """Load credentials from cred.yml"""
    with open('cred.yml', 'r', encoding='utf-8') as f:
        cred = yaml.load(f, Loader=yaml.FullLoader)
    return cred


def login_breeze_fresh() -> BreezeConnect:
    """Login to Breeze API"""
    CRED_JSON = Path('cred.json')
    cred = load_creds()
    api_key = cred.get('api_key') or cred.get('API_KEY')
    api_secret: Optional[str] = None
    session_key: Optional[str] = None

    if CRED_JSON.exists():
        with open(CRED_JSON, 'r', encoding='utf-8') as jf:
            j = json.load(jf)
        api_secret = j.get('API_SECRET') or cred.get('api_secret') or cred.get('API_SECRET')
        session_key = j.get('SESSION_TOKEN')
    else:
        api_secret = cred.get('api_secret') or cred.get('API_SECRET')
        # You'll need to get session token manually

    print(f"  API Key: {api_key[:10]}...")
    print(f"  API Secret: {'YES' if api_secret else 'NO'}")
    print(f"  Session Token: {'YES' if session_key else 'NO'}")

    api = BreezeConnect(api_key=api_key)
    api.generate_session(api_secret=api_secret, session_token=session_key)

    print("  [OK] Breeze API session created")
    return api


def load_expiries():
    """Load NIFTY expiry dates from expiries.json"""
    expiries_path = Path('expiries.json')
    if not expiries_path.exists():
        # Try to find it in breeze historical options directory
        alt_path = Path(__file__).parent.parent.parent / "Desktop" / "option buying" / "breeze historical options" / "expiries.json"
        if alt_path.exists():
            expiries_path = alt_path
        else:
            raise FileNotFoundError("expiries.json not found. Please copy it to current directory.")

    with open(expiries_path, 'r') as f:
        items = json.load(f)
    parsed = [datetime.strptime(x, '%d-%b-%Y').date() for x in items]
    return parsed


def nearest_expiry(trading_date, expiries):
    """Find nearest expiry date for a given trading date"""
    future = [e for e in expiries if e >= trading_date]
    if future:
        return future[0]
    return expiries[-1]


def round_to_strike(price, step=50):
    """Round price to nearest valid strike"""
    return int(round(price / step) * step)


def get_required_strikes_for_day(spot_price, symbol_gap=300, num_strikes=3):
    """
    Get the strikes we'll actually need for this day.

    Args:
        spot_price: NIFTY spot price for the day
        symbol_gap: Strike distance from spot (default 300)
        num_strikes: Number of strikes on each side (default 3 for safety)

    Returns:
        List of strike prices to download
    """
    strikes = set()

    # Base strangle strikes
    pe_strike = round_to_strike(spot_price - symbol_gap)
    ce_strike = round_to_strike(spot_price + symbol_gap)
    strikes.add(pe_strike)
    strikes.add(ce_strike)

    # Add nearby strikes for Survivor adjustments
    # (in case spot moves during the day)
    for i in range(1, num_strikes + 1):
        strikes.add(pe_strike - (i * 50))  # Lower PEs
        strikes.add(pe_strike + (i * 50))  # Higher PEs
        strikes.add(ce_strike - (i * 50))  # Lower CEs
        strikes.add(ce_strike + (i * 50))  # Higher CEs

    return sorted(list(strikes))


def download_spot_data(api, start_date, end_date, db_url='sqlite:///breeze_nifty.db'):
    """
    Download NIFTY spot data for the date range.

    Args:
        api: Breeze API instance
        start_date: Start date
        end_date: End date
        db_url: Database URL

    Returns:
        DataFrame with spot data
    """
    print("\n" + "=" * 60)
    print("STEP 1: DOWNLOADING NIFTY SPOT DATA")
    print("=" * 60)

    all_data = []
    current_date = start_date

    while current_date <= end_date:
        # Skip weekends
        if current_date.weekday() > 4:
            current_date += timedelta(days=1)
            continue

        print(f"\nFetching spot data for {current_date.date()}...")

        try:
            data = api.get_historical_data_v2(
                interval="1minute",
                from_date=f"{current_date.strftime('%Y-%m-%dT09:15:00.000Z')}",
                to_date=f"{current_date.strftime('%Y-%m-%dT15:30:00.000Z')}",
                stock_code="NIFTY",
                exchange_code="NSE",
                product_type="cash"
            )

            if data and 'Success' in data and data['Success']:
                df = pd.DataFrame(data['Success'])
                if not df.empty:
                    df = df.rename(columns={
                        'datetime': 'time',
                        'open': 'open',
                        'high': 'high',
                        'low': 'low',
                        'close': 'close',
                        'volume': 'volume'
                    })
                    df['time'] = pd.to_datetime(df['time'])
                    df['symbol'] = 'NIFTY'
                    all_data.append(df)
                    print(f"  [OK] Fetched {len(df)} bars")
            else:
                print(f"  [WARN] No data returned")

        except Exception as e:
            print(f"  [ERROR] {e}")

        current_date += timedelta(days=1)
        time.sleep(0.5)  # Rate limiting

    if all_data:
        combined_df = pd.concat(all_data, ignore_index=True)

        # Save to database
        if db_url.startswith('sqlite:///'):
            db_file = db_url.replace('sqlite:///', '')
            conn = sqlite3.connect(db_file)

            # Create table if not exists
            combined_df.to_sql('nifty_spot', conn, if_exists='replace', index=False)
            conn.close()

            print(f"\n[OK] Saved {len(combined_df)} spot bars to database")
            return combined_df

    print("\n[WARN] No spot data downloaded")
    return None


def fetch_and_save_strike(api, scrip, exch, expiry_date, start_datetime, end_datetime, strike, option_type, export_path):
    """Fetch a single strike from Breeze and save to CSV"""
    try:
        right = 'call' if option_type == 'CE' else 'put'

        response = api.get_historical_data_v2(
            interval="1minute",
            from_date=start_datetime.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            to_date=end_datetime.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            stock_code=scrip,
            exchange_code=exch,
            product_type="options",
            expiry_date=expiry_date.strftime("%Y-%m-%dT07:00:00.000Z"),
            right=right,
            strike_price=str(strike)
        )

        if response['Status'] == 200 and response['Success']:
            data = response['Success']
            if data:
                # Convert to DataFrame
                df = pd.DataFrame(data)

                # Add symbol column
                symbol = f"{scrip}_{expiry_date.strftime('%Y%m%d')}_{strike}_{option_type}"
                df['symbol'] = symbol
                df['time'] = pd.to_datetime(df['datetime'])

                # Select columns
                df = df[['symbol', 'time', 'open', 'high', 'low', 'close', 'volume']]

                # Save to CSV
                filename = f"{symbol}.csv"
                filepath = os.path.join(export_path, filename)
                df.to_csv(filepath, index=False)

                return True

        return False

    except Exception as e:
        print(f"      Error: {e}")
        return False


def ingest_csvs_to_db(csv_dir, db_url, table_name):
    """Ingest all CSVs in directory to database"""
    # Connect to database
    if db_url.startswith('sqlite:///'):
        db_file = db_url.replace('sqlite:///', '')
        conn = sqlite3.connect(db_file)
    else:
        raise ValueError("Only SQLite databases supported")

    total_rows = 0
    csv_files = list(Path(csv_dir).glob('*.csv'))

    for csv_file in csv_files:
        df = pd.read_csv(csv_file)
        df.to_sql(table_name, conn, if_exists='append', index=False)
        total_rows += len(df)

    conn.close()
    return total_rows


def download_survivor_data(start_date, end_date, db_url='sqlite:///breeze_nifty.db', table='options_intraday'):
    """
    Download spot and option data for Survivor strategy.

    Downloads in two steps:
    1. NIFTY spot data (1-minute bars)
    2. Targeted option strikes based on spot prices
    """
    print("=" * 60)
    print("SURVIVOR STRATEGY - DATA DOWNLOAD")
    print("=" * 60)
    print(f"Period: {start_date.date()} to {end_date.date()}")
    print(f"Database: {db_url}")
    print("=" * 60)

    # Login to Breeze
    print("\nLogging into Breeze...")
    api = login_breeze_fresh()

    # Step 1: Download spot data
    spot_df = download_spot_data(api, start_date, end_date, db_url)

    if spot_df is None or spot_df.empty:
        print("\n[ERROR] No spot data downloaded. Cannot proceed with option download.")
        return

    # Step 2: Download option data
    print("\n" + "=" * 60)
    print("STEP 2: DOWNLOADING OPTION DATA")
    print("=" * 60)

    # Get daily closing prices from downloaded spot data
    print("\nCalculating daily closing prices from spot data...")
    spot_df['date'] = pd.to_datetime(spot_df['time']).dt.date
    daily_closes = spot_df.groupby('date')['close'].last().reset_index()
    daily_closes.columns = ['date', 'close']
    print(f"  Found {len(daily_closes)} trading days")

    # Load expiries
    expiries = load_expiries()
    print(f"  Loaded {len(expiries)} expiry dates")

    total_days = len(daily_closes)
    total_contracts = 0

    for idx, row in daily_closes.iterrows():
        day = row['date']
        spot_price = float(row['close'])

        print(f"\n[{idx + 1}/{total_days}] Processing {day} (spot: {spot_price:.0f})")

        # Get expiry for this day
        expiry = nearest_expiry(day, expiries)
        print(f"  Expiry: {expiry}")

        # Get required strikes
        strikes = get_required_strikes_for_day(spot_price, symbol_gap=300, num_strikes=3)
        print(f"  Strikes needed: {len(strikes)} ({min(strikes)} to {max(strikes)})")

        # Download data for these strikes
        start_dt = datetime.combine(day, datetime.min.time().replace(hour=9, minute=15))
        end_dt = datetime.combine(day, datetime.min.time().replace(hour=15, minute=30))
        expiry_dt = datetime(expiry.year, expiry.month, expiry.day)

        with tempfile.TemporaryDirectory() as tmp:
            print(f"  Downloading {len(strikes)} strikes × 2 (CE/PE) = {len(strikes) * 2} contracts...")

            downloaded = 0
            for strike in strikes:
                for option_type in ['CE', 'PE']:
                    if fetch_and_save_strike(api, 'NIFTY', 'NFO', expiry_dt, start_dt, end_dt, strike, option_type, tmp):
                        downloaded += 1
                    time.sleep(0.1)  # Rate limiting

            print(f"  Downloaded: {downloaded} contracts")

            # Ingest to database
            if downloaded > 0:
                print(f"  Ingesting to database...")
                rows = ingest_csvs_to_db(tmp, db_url, table)
                print(f"  [OK] Ingested {rows} rows")
                total_contracts += downloaded

        # Rate limiting between days
        time.sleep(1)

    print("\n" + "=" * 60)
    print("DOWNLOAD COMPLETE")
    print("=" * 60)
    print(f"Spot data: YES ({len(spot_df)} bars)")
    print(f"Total days: {total_days}")
    print(f"Total option contracts: {total_contracts}")
    print(f"Database: {db_url}")
    print("=" * 60)


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='Download spot and option data for Survivor strategy')
    parser.add_argument('--start', required=True, help='Start date YYYY-MM-DD')
    parser.add_argument('--end', required=True, help='End date YYYY-MM-DD')
    parser.add_argument('--db-url', default='sqlite:///breeze_nifty.db', help='Database URL')
    parser.add_argument('--table', default='options_intraday', help='Table name for options')

    args = parser.parse_args()

    start_date = datetime.strptime(args.start, '%Y-%m-%d')
    end_date = datetime.strptime(args.end, '%Y-%m-%d')

    download_survivor_data(
        start_date=start_date,
        end_date=end_date,
        db_url=args.db_url,
        table=args.table
    )
