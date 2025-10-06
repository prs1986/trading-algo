import argparse
import datetime
import yaml
import os
import pandas as pd
from brokers.backtest import BacktestBroker
from strategy.survivor import SurvivorStrategy
from orders import OrderTracker
from logger import logger

def main():
    parser = argparse.ArgumentParser(
        description="Backtest the Survivor strategy using historical options data.",
        formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--start-date", required=True, help="Start date for backtesting (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date for backtesting (YYYY-MM-DD)")
    parser.add_argument("--symbol-initials", required=True, help="The option symbol series to use (e.g., NIFTY25JAN30)")
    parser.add_argument(
        "--config-file",
        default="strategy/configs/survivor.yml",
        help="Path to the strategy config file.\n"
             "Ensure the 'symbol_initials' in this file matches the command-line argument for consistency."
    )
    args = parser.parse_args()

    try:
        start_date = datetime.datetime.strptime(args.start_date, "%Y-%m-%d").date()
        end_date = datetime.datetime.strptime(args.end_date, "%Y-%m-%d").date()
    except ValueError:
        logger.error("Invalid date format. Please use YYYY-MM-DD.")
        return

    # Load strategy configuration
    with open(args.config_file, 'r') as f:
        config = yaml.safe_load(f)['default']

    # Ensure config matches the command-line argument for clarity
    config['symbol_initials'] = args.symbol_initials

    # Initialize the backtesting broker
    try:
        broker = BacktestBroker(start_date=start_date, end_date=end_date, symbol_initials=args.symbol_initials)
    except Exception as e:
        logger.error(f"Failed to initialize BacktestBroker: {e}")
        return

    order_tracker = OrderTracker()
    broker.download_instruments()

    # Initialize the strategy in backtest mode
    strategy = SurvivorStrategy(broker, config, order_tracker, mode='backtest')

    # Get the timeline of unique timestamps to iterate over
    timeline = broker.get_timeline()
    if timeline.empty:
        logger.error("No historical timeline could be generated. Exiting.")
        return

    # Initialize strategy state with the very first NIFTY price
    first_timestamp = timeline[0]
    broker.set_time(first_timestamp)
    initial_nifty_quote = broker.get_quote("NSE:NIFTY 50")
    if not initial_nifty_quote:
        logger.error("Could not get initial NIFTY price to start the strategy.")
        return
    strategy.initialize_state(initial_price=initial_nifty_quote["NSE:NIFTY 50"]['last_price'])

    logger.info("Starting backtest...")
    # Main backtesting loop - iterate through time
    for current_timestamp in timeline:
        broker.set_time(current_timestamp)

        # Get the synthetic NIFTY price for the current timestamp
        nifty_quote = broker.get_quote("NSE:NIFTY 50")
        if not nifty_quote:
            continue # Skip if no NIFTY price is available for this timestamp

        # The strategy's on_ticks_update expects a specific dictionary structure
        # In live trading, this comes from the websocket. Here, we simulate it.
        tick_data_for_strategy = {
            'last_price': nifty_quote["NSE:NIFTY 50"]['last_price'],
            'instrument_token': nifty_quote["NSE:NIFTY 50"]['instrument_token']
        }

        strategy.on_ticks_update(tick_data_for_strategy)

    logger.info("Backtest finished.")

    # Print a summary of trades
    logger.info("--- Backtest Summary ---")
    all_orders = order_tracker.get_all_orders()
    if not all_orders:
        logger.info("No trades were executed.")
    else:
        for order in all_orders:
            logger.info(
                f"Order ID: {order['order_id']}, "
                f"Timestamp: {order.get('timestamp', 'N/A')}, "
                f"Symbol: {order['symbol']}, "
                f"Quantity: {order['quantity']}, "
                f"Type: {order['transaction_type']}"
            )
    logger.info("----------------------")


if __name__ == "__main__":
    main()