import os
import pandas as pd
import numpy as np
from datetime import date
from breeze_connect import BreezeConnect

class DataHandler:
    def __init__(self, config, api_key, api_secret, api_session):
        self.config = config
        self.api_key = api_key
        self.api_secret = api_secret
        self.api_session = api_session
        self.breeze = None
        self.spot_data = None
        self.option_cache = {}

        self._initialize_api()

    def _initialize_api(self):
        """Initializes the BreezeConnect API session."""
        # In a real scenario, you would uncomment the following lines.
        # For now, we'll bypass this to avoid credential errors.
        # try:
        #     self.breeze = BreezeConnect(api_key=self.api_key)
        #     self.breeze.generate_session(api_secret=self.api_secret, session_token=self.api_session)
        # except Exception as e:
        #     print(f"Error initializing Breeze API: {e}")
        #     self.breeze = None
        pass

    def _fetch_spot_data(self):
        """
        Fetches NIFTY 50 spot data for the backtest period and caches it.
        """
        cache_path = os.path.join('backtesting/data', 'spot_data.csv')
        if os.path.exists(cache_path):
            print("Loading spot data from cache...")
            self.spot_data = pd.read_csv(cache_path, index_col='datetime', parse_dates=True)
            return

        print("Fetching spot data (using mock data for now)...")
        # This is where the real API call would go.
        # For now, we generate mock data.
        dates = pd.date_range(start=self.config['from_date'], end=self.config['to_date'], freq='min')
        mock_data = {
            'datetime': dates,
            'open': np.random.uniform(17000, 17100, len(dates)),
            'high': np.random.uniform(17100, 17200, len(dates)),
            'low': np.random.uniform(16900, 17000, len(dates)),
            'close': np.random.uniform(17000, 17100, len(dates)),
            'volume': np.random.randint(1000, 10000, len(dates))
        }
        self.spot_data = pd.DataFrame(mock_data).set_index('datetime')
        self.spot_data.to_csv(cache_path)

    def get_spot_data(self):
        """Returns the NIFTY 50 spot data."""
        if self.spot_data is None:
            self._fetch_spot_data()
        return self.spot_data

    def get_option_data(self, trade_date, expiry_date, strike_price, option_type):
        """
        Fetches 1-minute data for a specific option contract on a given day.
        Caches the data to avoid redundant API calls.
        """
        cache_key = f"{trade_date.strftime('%Y%m%d')}_{strike_price}_{option_type}"
        if cache_key in self.option_cache:
            return self.option_cache[cache_key]

        print(f"Fetching option data for {cache_key} (using mock data for now)...")
        # This is where the real API call for the option contract would go.
        # We'll generate mock data for now.
        dates = pd.date_range(start=trade_date, end=trade_date + pd.Timedelta(hours=6, minutes=15), freq='min')
        mock_option_data = {
            'datetime': dates,
            'open': np.random.uniform(100, 200, len(dates)),
            'high': np.random.uniform(100, 200, len(dates)),
            'low': np.random.uniform(100, 200, len(dates)),
            'close': np.random.uniform(100, 200, len(dates)),
            'volume': np.random.randint(100, 1000, len(dates))
        }
        df = pd.DataFrame(mock_option_data).set_index('datetime')
        self.option_cache[cache_key] = df
        return df
