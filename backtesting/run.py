import os
import pandas as pd
from backtesting.data_handler import DataHandler
import yaml
from backtesting.broker import SimulationBroker
from backtesting.strategy import SurvivorStrategy
from backtesting.performance import PerformanceReporter
from backtesting import utils

def run_backtest():
    """
    Main function to run the backtest.
    """
    # 1. Load Configuration
    with open('backtesting/config.yml', 'r') as f:
        config = yaml.safe_load(f)
    api_key = os.getenv("ICICI_API_KEY")
    api_secret = os.getenv("ICICI_API_SECRET")
    api_session = os.getenv("ICICI_API_SESSION")

    # 2. Initialize Components
    data_handler = DataHandler(config, api_key, api_secret, api_session)
    broker = SimulationBroker(data_handler, config)
    strategy = SurvivorStrategy(broker, data_handler, utils, config)

    # 3. Get Spot Data
    spot_data = data_handler.get_spot_data()

    # 4. Run the Simulation
    print("Running backtest simulation...")
    for timestamp, row in spot_data.iterrows():
        strategy.on_bar(timestamp, row['close'])
        broker.get_pnl(timestamp)

    # Close any open positions at the end of the backtest
    broker.close_all_positions(spot_data.index[-1])
    print("Backtest simulation complete.")

    # 5. Generate Performance Report
    pnl_series = pd.Series(broker.pnl_history)
    trade_log = broker.trade_log
    reporter = PerformanceReporter(pnl_series, trade_log, config)
    reporter.generate_report()

if __name__ == '__main__':
    run_backtest()
