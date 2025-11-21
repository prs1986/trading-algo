import os
import sys
import yaml
import pandas as pd
from datetime import datetime
from backtest.data_fetcher import DataFetcher
from backtest.engine import BacktestEngine
from backtest.performance import PerformanceCalculator
from strategy.survivor import SurvivorStrategy
from backtest.broker import MockBroker
from orders import OrderTracker

def run_backtest():
    """
    Runs the backtest.
    """
    # Load configuration
    config_file = os.path.join(os.path.dirname(__file__), "../strategy/configs/survivor.yml")
    with open(config_file, 'r') as f:
        config = yaml.safe_load(f)['default']

    # Load backtest parameters
    with open(os.path.join(os.path.dirname(__file__), "config.yml"), 'r') as f:
        backtest_params = yaml.safe_load(f)['backtest_parameters']

    # Load data
    data_fetcher = DataFetcher(os.getenv("ICICI_API_KEY"), os.getenv("ICICI_API_SECRET"), os.getenv("ICICI_API_SESSION"))

    if backtest_params['product_type'] == 'cash':
        data = data_fetcher.fetch_historical_data(
            stock_code=backtest_params['stock_code'],
            exchange_code=backtest_params['exchange_code'],
            interval=backtest_params['interval'],
            from_date=backtest_params['from_date'],
            to_date=backtest_params['to_date'],
            product_type=backtest_params['product_type'],
            expiry_date=None,
            right=None,
            strike_price=None
        )
    else:
        data = data_fetcher.fetch_historical_data(
            stock_code=backtest_params['stock_code'],
            exchange_code=backtest_params['exchange_code'],
            interval=backtest_params['interval'],
            from_date=backtest_params['from_date'],
            to_date=backtest_params['to_date'],
            product_type=backtest_params['product_type'],
            expiry_date=backtest_params['expiry_date'],
            right=backtest_params['right'],
            strike_price=backtest_params['strike_price']
        )

    if not data or data.get('Success') is None:
        print("Could not fetch data.")
        return

    df = pd.DataFrame(data['Success'])
    df['datetime'] = pd.to_datetime(df['datetime'])
    df = df.set_index('datetime')
    df['last_price'] = df['close'].astype(float)

    # Initialize the strategy
    broker = MockBroker(df)
    order_tracker = OrderTracker()
    strategy = SurvivorStrategy(broker, config, order_tracker, backtest=True)

    # Run the backtest
    engine = BacktestEngine(strategy, df)
    engine.run()

    # Close any open positions at the end of the backtest
    strategy.close_positions(df.iloc[-1])

    # Calculate performance metrics
    results = engine.get_results()
    trades = engine.get_trades()
    performance_calculator = PerformanceCalculator(results, trades)
    summary = performance_calculator.get_summary()
    print(summary)
    performance_calculator.save_to_csv("backtest_results.csv")

if __name__ == '__main__':
    run_backtest()
