import os
import pandas as pd
import numpy as np
import sqlite3
import yaml
from datetime import date, datetime, timedelta
from pathlib import Path
from breeze_connect import BreezeConnect


class DataHandler:
    """
    Enhanced data handler that integrates with ICICI Breeze API and local database.

    Data source priority:
    1. Local cache (fastest)
    2. SQLite database (from build_db.py)
    3. Daily CSV file (for spot data)
    4. Breeze API (if credentials available)
    5. Mock data (fallback)
    """

    def __init__(self, config, api_key=None, api_secret=None, api_session=None):
        self.config = config
        self.api_key = api_key
        self.api_secret = api_secret
        self.api_session = api_session
        self.breeze = None
        self.spot_data = None
        self.option_cache = {}

        # Paths to data sources
        # Paths to data sources
        self.base_dir = Path(__file__).parent.parent
        self.db_path = self.base_dir / "breeze_nifty.db"
        self.daily_csv_path = self.base_dir / "NIFTY_Daily_2023_to_today.csv"
        self.cred_path = self.base_dir / "cred.yml"
        self.cache_dir = Path('backtesting/data')
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        # Check what data sources are available
        self.has_database = self.db_path.exists()
        self.has_daily_csv = self.daily_csv_path.exists()
        self.has_credentials = self.cred_path.exists()

        print(f"\nData sources available:")
        print(f"  Database: {'YES' if self.has_database else 'NO'} ({self.db_path})")
        print(f"  Daily CSV: {'YES' if self.has_daily_csv else 'NO'} ({self.daily_csv_path})")
        print(f"  Credentials: {'YES' if self.has_credentials else 'NO'}")

        # Initialize Breeze API if credentials available
        if api_key and api_secret and api_session:
            self._initialize_api()

    def _initialize_api(self):
        """Initialize BreezeConnect API session"""
        try:
            print("\nInitializing Breeze API...")
            self.breeze = BreezeConnect(api_key=self.api_key)
            self.breeze.generate_session(
                api_secret=self.api_secret,
                session_token=self.api_session
            )
            print("  [OK] Breeze API initialized")
        except Exception as e:
            print(f"  [WARN] Could not initialize Breeze API: {e}")
            self.breeze = None

    def _fetch_spot_data(self):
        """
        Fetch NIFTY spot data from available sources.
        Priority: Cache -> Daily CSV -> Database -> Mock
        """
        cache_path = self.cache_dir / 'spot_data.csv'

        # 1. Try cache first
        if cache_path.exists():
            print("Loading spot data from cache...")
            self.spot_data = pd.read_csv(cache_path, index_col='datetime', parse_dates=True)
            print(f"  [OK] Loaded {len(self.spot_data)} bars from cache")
            return

        # 2. Try database (if it has spot data table) - PRIORITY OVER DAILY CSV
        if self.has_database:
            print("Trying to load spot data from database...")
            try:
                conn = sqlite3.connect(str(self.db_path))

                # Check if there's a spot data table
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
                tables = [row[0] for row in cursor.fetchall()]

                if 'nifty_spot' in tables:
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

                    if not self.spot_data.empty:
                        self.spot_data.to_csv(cache_path)
                        print(f"  [OK] Loaded {len(self.spot_data)} bars from database")
                        conn.close()
                        return

                conn.close()
            except Exception as e:
                print(f"  [ERROR] Failed to load from database: {e}")

        # 3. Try daily CSV (expand to 1-minute) - FALLBACK
        if self.has_daily_csv:
            print(f"Loading NIFTY data from daily CSV...")
            try:
                df = pd.read_csv(self.daily_csv_path)
                df.columns = [c.strip() for c in df.columns]
                df['Date'] = pd.to_datetime(df['Date'])

                # Filter date range
                from_date = pd.to_datetime(self.config['from_date'])
                to_date = pd.to_datetime(self.config['to_date'])
                df = df[(df['Date'] >= from_date) & (df['Date'] <= to_date)]

                if df.empty:
                    print(f"  [WARN] No data in CSV for date range {from_date} to {to_date}")
                else:
                    # Expand daily data to 1-minute bars with linear interpolation
                    minute_data = []
                    for _, row in df.iterrows():
                        day = row['Date']
                        open_price = float(row['Open'])
                        close_price = float(row['Close'])
                        high_price = float(row['High'])
                        low_price = float(row['Low'])

                        # Generate 1-minute bars from 9:15 to 15:30
                        times = pd.date_range(
                            start=f"{day.date()} 09:15:00",
                            end=f"{day.date()} 15:30:00",
                            freq='1min'
                        )

                        num_bars = len(times)
                        # Simple linear interpolation from Open to Close
                        prices = np.linspace(open_price, close_price, num_bars)

                        for i, t in enumerate(times):
                            price = prices[i]
                            minute_data.append({
                                'datetime': t,
                                'open': price,
                                'high': price, # simplified
                                'low': price,  # simplified
                                'close': price,
                                'volume': 0
                            })

                    self.spot_data = pd.DataFrame(minute_data).set_index('datetime')
                    self.spot_data.to_csv(cache_path)
                    print(f"  [OK] Loaded {len(df)} days, expanded to {len(self.spot_data)} 1-min bars (interpolated)")
                    return
            except Exception as e:
                print(f"  [ERROR] Failed to load daily CSV: {e}")

        # 4. Try API (fetch historical data)
        if self.breeze:
            print("Fetching spot data from Breeze API...")
            try:
                api_data = self._fetch_spot_from_api()
                if api_data is not None and not api_data.empty:
                    self.spot_data = api_data
                    self.spot_data.to_csv(cache_path)
                    print(f"  [OK] Fetched {len(self.spot_data)} bars from API")
                    return
            except Exception as e:
                print(f"  [ERROR] Failed to fetch from API: {e}")

        # No real data available - raise error
        raise ValueError(
            f"No spot data available for period {self.config['from_date']} to {self.config['to_date']}. "
            "Please ensure database, CSV, or API credentials are properly configured."
        )

    def _fetch_spot_from_api(self):
        """Fetch NIFTY spot data from Breeze API"""
        all_data = []

        from_date = pd.to_datetime(self.config['from_date'])
        to_date = pd.to_datetime(self.config['to_date'])

        current_date = from_date
        while current_date <= to_date:
            # Skip weekends
            if current_date.weekday() > 4:
                current_date += timedelta(days=1)
                continue

            print(f"  Fetching NIFTY spot for {current_date.date()}...")

            try:
                data = self.breeze.get_historical_data_v2(
                    interval="1minute",
                    from_date=f"{current_date.strftime('%Y-%m-%dT09:15:00.000Z')}",
                    to_date=f"{current_date.strftime('%Y-%m-%dT15:30:00.000Z')}",
                    stock_code="NIFTY",
                    exchange_code="NSE",
                    product_type="cash"  # Index data is usually under cash/spot
                )

                if data and 'Success' in data and data['Success']:
                    df = pd.DataFrame(data['Success'])
                    if not df.empty:
                        df = df.rename(columns={
                            'datetime': 'datetime',
                            'open': 'open',
                            'high': 'high',
                            'low': 'low',
                            'close': 'close',
                            'volume': 'volume'
                        })
                        df['datetime'] = pd.to_datetime(df['datetime'])
                        df = df.set_index('datetime')
                        df = df[['open', 'high', 'low', 'close', 'volume']]
                        df = df.astype(float)
                        all_data.append(df)
                else:
                     print(f"    No data or error: {data.get('Error', 'Unknown')}")

            except Exception as e:
                print(f"    Error fetching date {current_date.date()}: {e}")

            current_date += timedelta(days=1)

        if all_data:
            return pd.concat(all_data).sort_index()
        return None

    def _generate_mock_spot_data(self, cache_path):
        """Generate mock spot data as fallback"""
        # Generate data only during market hours (9:15 AM - 3:30 PM)
        from_date = pd.to_datetime(self.config['from_date'])
        to_date = pd.to_datetime(self.config['to_date'])

        # Create list of all trading days
        all_dates = pd.date_range(start=from_date, end=to_date, freq='D')

        minute_data = []
        for day in all_dates:
            # Skip weekends (Saturday=5, Sunday=6)
            if day.weekday() >= 5:
                continue

            # Generate 1-minute bars from 9:15 to 15:30
            times = pd.date_range(
                start=f"{day.date()} 09:15:00",
                end=f"{day.date()} 15:30:00",
                freq='1min'
            )

            for t in times:
                minute_data.append(t)

        dates = pd.DatetimeIndex(minute_data)

        # Generate more realistic random walk
        np.random.seed(42)
        base_price = 17100
        returns = np.random.normal(0, 0.001, len(dates))
        prices = base_price * np.exp(np.cumsum(returns))

        mock_data = {
            'datetime': dates,
            'open': prices,
            'high': prices * 1.001,
            'low': prices * 0.999,
            'close': prices,
            'volume': np.random.randint(1000, 10000, len(dates))
        }

        self.spot_data = pd.DataFrame(mock_data).set_index('datetime')
        self.spot_data.to_csv(cache_path)
        print(f"  [OK] Generated {len(self.spot_data)} mock bars (market hours only)")

    def get_spot_data(self):
        """Returns the NIFTY 50 spot data"""
        if self.spot_data is None:
            self._fetch_spot_data()
        return self.spot_data

    def get_option_data(self, trade_date, expiry_date, strike_price, option_type):
        """
        Fetch 1-minute data for a specific option contract.
        Priority: Cache -> Database -> Breeze API -> Mock
        """
        cache_key = f"{trade_date.strftime('%Y%m%d')}_{strike_price}_{option_type}"

        # 1. Check memory cache
        if cache_key in self.option_cache:
            return self.option_cache[cache_key]

        # 2. Check file cache
        cache_file = self.cache_dir / f"option_{cache_key}.csv"
        if cache_file.exists():
            df = pd.read_csv(cache_file, index_col='datetime', parse_dates=True)
            self.option_cache[cache_key] = df
            return df

        # 3. Try database
        if self.has_database:
            df = self._fetch_option_from_db(trade_date, expiry_date, strike_price, option_type)
            if df is not None and not df.empty:
                df.to_csv(cache_file)
                self.option_cache[cache_key] = df
                return df

        # 4. Try Breeze API
        if self.breeze:
            df = self._fetch_option_from_api(trade_date, expiry_date, strike_price, option_type)
            if df is not None and not df.empty:
                df.to_csv(cache_file)
                self.option_cache[cache_key] = df
                return df

        # No real data available
        print(f"[WARN] No option data available for {cache_key}")
        print(f"  Tried: Database, API")
        print(f"  Please download data for this strike or use a different date range")
        return None

    def _fetch_option_from_db(self, trade_date, expiry_date, strike_price, option_type):
        """Fetch option data from local SQLite database with nearest strike fallback"""
        if not self.has_database:
            return None

        conn = None # Initialize conn to None
        try:
            conn = sqlite3.connect(str(self.db_path))

            # Build symbol based on database schema
            # Database format: NIFTY_20240125_20800_CE
            symbol = f"NIFTY_{expiry_date.strftime('%Y%m%d')}_{strike_price}_{option_type}"

            # Query (adjust column names based on your schema)
            # Database stores time as string "YYYY-MM-DD HH:MM:SS"
            query = """
            SELECT time as datetime, open, high, low, close, volume
            FROM options_intraday
            WHERE symbol = ?
            AND time LIKE ?
            ORDER BY time
            """

            date_pattern = f"{trade_date.strftime('%Y-%m-%d')}%"

            df = pd.read_sql_query(
                query,
                conn,
                params=(symbol, date_pattern),
                parse_dates=['datetime']
            )

            # If exact strike not found, try to find nearest available strike
            if df.empty:
                print(f"  Exact strike {strike_price} not found, searching for nearest...")

                # Find all available strikes for this expiry and option type on this date
                nearest_query = """
                SELECT DISTINCT symbol
                FROM options_intraday
                WHERE symbol LIKE ?
                AND time LIKE ?
                """

                pattern = f"NIFTY_{expiry_date.strftime('%Y%m%d')}_%_{option_type}"
                available_df = pd.read_sql_query(
                    nearest_query,
                    conn,
                    params=(pattern, date_pattern)
                )

                if not available_df.empty:
                    # Extract strikes from symbols
                    available_df['strike'] = available_df['symbol'].str.extract(r'_(\d+)_')[0].astype(int)

                    # Find nearest strike
                    available_df['distance'] = abs(available_df['strike'] - strike_price)
                    nearest = available_df.loc[available_df['distance'].idxmin()]
                    nearest_strike = nearest['strike']
                    nearest_symbol = nearest['symbol']

                    print(f"  Using nearest strike: {nearest_strike} (requested: {strike_price})")

                    # Fetch data for nearest strike
                    df = pd.read_sql_query(
                        query,
                        conn,
                        params=(nearest_symbol, date_pattern),
                        parse_dates=['datetime']
                    )
                    # Update symbol for logging if nearest was used
                    symbol = nearest_symbol

            if not df.empty:
                df = df.set_index('datetime')

                # Row-level sanity check
                original_len = len(df)
                df = df[df['close'] < 5000]
                if len(df) < original_len:
                    print(f"  [WARN] Removed {original_len - len(df)} suspicious DB data points for {symbol}")

                return df

        except Exception as e:
            print(f"  [ERROR] Database query failed: {e}")
        finally:
            if conn: # Check if conn was successfully created
                conn.close()

        return None

    def _fetch_option_from_api(self, trade_date, expiry_date, strike_price, option_type):
        """Fetch option data from Breeze API"""
        try:
            # Convert to Breeze API format
            right = "call" if option_type == "CE" else "put"

            # Format dates for API
            from_date = datetime.combine(trade_date, datetime.min.time().replace(hour=9, minute=15))
            to_date = datetime.combine(trade_date, datetime.min.time().replace(hour=15, minute=30))

            # Call Breeze API
            response = self.breeze.get_historical_data_v2(
                interval="1minute",
                from_date=from_date.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                to_date=to_date.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                stock_code="NIFTY",
                exchange_code="NFO",
                product_type="options",
                expiry_date=expiry_date.strftime("%Y-%m-%dT07:00:00.000Z"),
                right=right,
                strike_price=str(strike_price)
            )

            if response['Status'] == 200 and response['Success']:
                # Convert to DataFrame
                data = response['Success']
                df = pd.DataFrame(data)
                df['datetime'] = pd.to_datetime(df['datetime'])
                df = df.set_index('datetime')
                df = df[['open', 'high', 'low', 'close', 'volume']]
                df = df.astype(float)

                # Row-level sanity check: Remove rows with suspicious prices (e.g. > 5000)
                # This handles cases where specific bars have bad data (like spot price)
                if not df.empty:
                    original_len = len(df)
                    df = df[df['close'] < 5000]
                    if len(df) < original_len:
                        print(f"  [WARN] Removed {original_len - len(df)} suspicious data points for {strike_price} {option_type}")

                return df

        except Exception as e:
            print(f"  [WARN] Breeze API error for {strike_price} {option_type}: {e}")

        return None

    def _generate_mock_option_data(self, trade_date):
        """Generate mock option data as fallback"""
        dates = pd.date_range(
            start=f"{trade_date} 09:15:00",
            end=f"{trade_date} 15:30:00",
            freq='min'
        )

        # Generate realistic option price decay
        np.random.seed(hash(trade_date) % (2**32))
        base_premium = np.random.uniform(50, 200)
        decay_rate = 0.0001
        noise = np.random.normal(0, 0.02, len(dates))

        premiums = base_premium * np.exp(-decay_rate * np.arange(len(dates)) + noise)

        mock_option_data = {
            'datetime': dates,
            'open': premiums,
            'high': premiums * 1.01,
            'low': premiums * 0.99,
            'close': premiums,
            'volume': np.random.randint(100, 1000, len(dates))
        }

        return pd.DataFrame(mock_option_data).set_index('datetime')
