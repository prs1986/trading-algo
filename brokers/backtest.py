import os
import pandas as pd
from maticalgos.historical import historical
from logger import logger
from dotenv import load_dotenv

load_dotenv()

class BacktestBroker:
    def __init__(self, start_date, end_date, symbol_initials):
        self.email = os.getenv("MATICALGOS_EMAIL")
        self.password = os.getenv("MATICALGOS_PASSWORD")
        self.start_date = start_date
        self.end_date = end_date
        self.symbol_initials = symbol_initials
        self.ma = None
        self.historical_data = None
        self.nifty_synthetic_data = None
        self.instruments_df = None
        self.current_time = None

        self._login()
        self._fetch_and_prepare_data()

    def _login(self):
        try:
            self.ma = historical(self.email)
            self.ma.login(self.password)
            logger.info("Maticalgos login successful.")
        except Exception as e:
            logger.error(f"Failed to login to Maticalgos: {e}")
            raise

    def _fetch_and_prepare_data(self):
        try:
            logger.info(f"Fetching historical data for NIFTY from {self.start_date} to {self.end_date}...")
            # Fetch all options data for the date range
            all_data = self.ma.get_data("nifty", self.start_date, self.end_date)
            if all_data is None or all_data.empty:
                raise Exception("No historical data returned from Maticalgos.")

            # Filter data for the specific option series we are interested in
            self.historical_data = all_data[all_data['symbol'].str.startswith(self.symbol_initials)].copy()
            if self.historical_data.empty:
                raise Exception(f"No data found for symbol series: {self.symbol_initials}")

            # Convert 'date' to datetime objects for proper sorting and indexing
            self.historical_data['date'] = pd.to_datetime(self.historical_data['date'])
            self.historical_data.set_index('date', inplace=True)
            self.historical_data.sort_index(inplace=True)

            logger.info("Historical options data fetched and prepared.")
            self._synthesize_nifty_data()

        except Exception as e:
            logger.error(f"Failed to fetch or prepare historical data: {e}")
            raise

    def _synthesize_nifty_data(self):
        # To create a proxy for the NIFTY 50 index price, we will use the strike price
        # of the option with the highest volume at each unique timestamp.
        logger.info("Synthesizing NIFTY 50 price data...")

        # Group by timestamp and find the row with the max volume for each group
        max_volume_indices = self.historical_data.groupby(self.historical_data.index)['volume'].idxmax()
        nifty_proxy_df = self.historical_data.loc[max_volume_indices].copy()

        # The 'strike' price of this highest-volume option will serve as our synthetic NIFTY price
        nifty_proxy_df['last_price'] = nifty_proxy_df['strike']

        self.nifty_synthetic_data = nifty_proxy_df[['last_price']]
        logger.info("NIFTY 50 price data synthesized successfully.")

    def get_timeline(self):
        # Returns the unique timestamps from the synthetic NIFTY data, which drives the backtest
        return self.nifty_synthetic_data.index.unique()

    def set_time(self, new_time):
        # Sets the current time for the broker, so it knows which data point to provide
        self.current_time = new_time

    def download_instruments(self, exchange="NFO"):
        # Simulate instrument download by creating a dataframe from unique symbols
        if self.historical_data is not None:
            unique_symbols = self.historical_data['symbol'].unique()
            df = pd.DataFrame(unique_symbols, columns=['tradingsymbol'])
            df['instrument_type'] = df['tradingsymbol'].apply(lambda x: x[-2:])
            df['strike'] = df['tradingsymbol'].apply(lambda x: int(x[-7:-2]))
            df['segment'] = exchange
            self.instruments_df = df
            logger.info("Simulated instrument download complete.")
        else:
            logger.error("Cannot download instruments without historical data.")

    def get_quote(self, symbol_code):
        if self.current_time is None:
            raise ValueError("Broker's current time is not set.")

        # If the strategy asks for the NIFTY 50 index price
        if symbol_code == "NSE:NIFTY 50":
            try:
                # Find the closest available data point in our synthetic timeline
                price = self.nifty_synthetic_data.asof(self.current_time)['last_price']
                return {symbol_code: {'last_price': price, 'instrument_token': 'NIFTY_50_SYNTHETIC'}}
            except (KeyError, IndexError):
                logger.warning(f"No synthetic NIFTY data available for time: {self.current_time}")
                return None

        # If the strategy asks for a specific option's price
        else:
            instrument_symbol = symbol_code.split(":")[1]
            try:
                # Find the closest available data point for that specific option
                instrument_data = self.historical_data[self.historical_data['symbol'] == instrument_symbol]
                price = instrument_data.asof(self.current_time)['close']
                return {symbol_code: {'last_price': price, 'instrument_token': instrument_symbol}}
            except (KeyError, IndexError):
                logger.warning(f"No data for {instrument_symbol} at time: {self.current_time}")
                # Fallback: return a zero price if no data is found for a specific option at that time
                return {symbol_code: {'last_price': 0, 'instrument_token': instrument_symbol}}


    def place_order(self, symbol, quantity, transaction_type, order_type, **kwargs):
        # Simulate order placement by logging the trade
        price_info = self.get_quote(f"NFO:{symbol}")
        price = price_info[f"NFO:{symbol}"]['last_price'] if price_info else 'N/A'

        log_message = (
            f"PLACING ORDER (SIMULATED) at {self.current_time}: "
            f"{transaction_type} {quantity} of {symbol} at {order_type} "
            f"(Market Price at time of order: {price})"
        )
        logger.info(log_message)
        return f"simulated_order_id_{pd.Timestamp.now().timestamp()}"