import os
import pandas as pd
from backtesting.data_handler import DataHandler
import yaml
from backtesting.broker import SimulationBroker
from backtesting.strategy import SurvivorStrategy
from backtesting.performance import PerformanceReporter
from backtesting import utils
from datetime import datetime

def run_backtest():
    """
    Main function to run the Survivor strategy backtest.
    """
    print("=" * 60)
    print("SURVIVOR STRATEGY BACKTEST")
    print("=" * 60)

    # 1. Load Configuration
    print("\n[1/6] Loading configuration...")
    with open('backtesting/config.yml', 'r') as f:
        config = yaml.safe_load(f)

    print(f"  Period: {config['from_date']} to {config['to_date']}")
    print(f"  Initial capital: Rs.{config['initial_cash']:,.0f}")
    print(f"  Active days: {config.get('active_days', [0, 1, 2])}")

    # Load credentials from file if env vars are missing
    api_key = os.getenv("ICICI_API_KEY")
    api_secret = os.getenv("ICICI_API_SECRET")
    api_session = os.getenv("ICICI_API_SESSION")

    if not (api_key and api_secret and api_session):
        try:
            # Try loading from cred.json (created by breeze_auth/login)
            if os.path.exists('cred.json'):
                with open('cred.json', 'r') as f:
                    import json
                    creds = json.load(f)
                    api_secret = creds.get('API_SECRET') or api_secret
                    api_session = creds.get('SESSION_TOKEN') or api_session

            # Try loading from cred.yml (static config)
            if os.path.exists('cred.yml'):
                with open('cred.yml', 'r') as f:
                    yml_creds = yaml.safe_load(f)
                    # Support both lowercase and uppercase keys
                    api_key = yml_creds.get('api_key') or yml_creds.get('API_KEY') or api_key
                    if not api_secret:
                        api_secret = yml_creds.get('api_secret') or yml_creds.get('API_SECRET')

            print(f"  Credentials loaded from file: Key={'YES' if api_key else 'NO'}, Secret={'YES' if api_secret else 'NO'}, Session={'YES' if api_session else 'NO'}")
        except Exception as e:
            print(f"  [WARN] Failed to load credentials from file: {e}")

    # 2. Initialize Components
    print("\n[2/6] Initializing components...")
    data_handler = DataHandler(config, api_key, api_secret, api_session)
    broker = SimulationBroker(data_handler, config)
    strategy = SurvivorStrategy(broker, data_handler, utils, config)
    print("  [OK] Data handler, broker, and strategy initialized")

    # 3. Get Spot Data
    print("\n[3/6] Loading spot data...")
    spot_data = data_handler.get_spot_data()
    print(f"  [OK] Loaded {len(spot_data)} bars")

    # 4. Run the Simulation
    print("\n[4/6] Running backtest simulation...")
    print("  (This may take a while with real data...)\n")

    total_bars = len(spot_data)
    last_pct = 0

    for i, (timestamp, row) in enumerate(spot_data.iterrows()):
        # Show progress every 10%
        pct = int((i / total_bars) * 100)
        if pct >= last_pct + 10:
            print(f"  Progress: {pct}% ({i}/{total_bars} bars)")
            last_pct = pct

        # Run strategy
        strategy.on_bar(timestamp, row['close'])
        broker.get_pnl(timestamp)

    # Close any open positions at the end of the backtest
    print("\n  Closing remaining positions...")
    broker.close_all_positions(spot_data.index[-1], reason="End of backtest")
    print("  [OK] Backtest simulation complete")

    # 5. Save Detailed Results
    print("\n[5/6] Saving detailed results...")

    # Trade log
    trade_log_df = broker.get_trade_log_df()
    if not trade_log_df.empty:
        trade_log_path = 'backtesting/reports/trade_log.csv'
        os.makedirs('backtesting/reports', exist_ok=True)
        trade_log_df.to_csv(trade_log_path, index=False)
        print(f"  [OK] Trade log saved: {trade_log_path} ({len(trade_log_df)} trades)")
    else:
        print("  [WARN] No trades executed")

    # Margin usage
    margin_df = broker.get_margin_usage_df()
    if not margin_df.empty:
        margin_path = 'backtesting/reports/margin_usage.csv'
        margin_df.to_csv(margin_path)
        print(f"  [OK] Margin usage saved: {margin_path}")

    # P&L history
    pnl_df = pd.DataFrame({
        'timestamp': list(broker.pnl_history.keys()),
        'pnl': list(broker.pnl_history.values())
    })
    pnl_path = 'backtesting/reports/pnl_history.csv'
    pnl_df.to_csv(pnl_path, index=False)
    print(f"  [OK] P&L history saved: {pnl_path}")

    # 6. Generate Performance Report
    print("\n[6/6] Generating performance report...")
    pnl_series = pd.Series(broker.pnl_history)
    trade_log = broker.trade_log
    reporter = PerformanceReporter(pnl_series, trade_log, config)
    reporter.generate_report()

    # Summary statistics
    print("\n" + "=" * 60)
    print("BACKTEST SUMMARY")
    print("=" * 60)

    if not trade_log_df.empty:
        total_trades = len(trade_log_df)
        total_costs = trade_log_df['total_cost'].sum()
        total_brokerage = trade_log_df['brokerage'].sum()
        total_stt = trade_log_df['stt'].sum()

        print(f"Total trades: {total_trades}")
        print(f"Total costs: Rs.{total_costs:,.2f}")
        print(f"  - Brokerage: Rs.{total_brokerage:,.2f}")
        print(f"  - STT: Rs.{total_stt:,.2f}")
        print(f"  - Other: Rs.{total_costs - total_brokerage - total_stt:,.2f}")

        # Exit breakdown
        exit_trades = trade_log_df[trade_log_df['reason'].str.contains('exit|close', case=False, na=False)]
        if not exit_trades.empty:
            print(f"\nExit breakdown:")
            for reason in exit_trades['reason'].unique():
                count = len(exit_trades[exit_trades['reason'] == reason])
                print(f"  - {reason}: {count}")

    final_capital = broker.get_current_capital()
    total_pnl = final_capital - config['initial_cash']
    pnl_pct = (total_pnl / config['initial_cash']) * 100

    print(f"\nFinal capital: Rs.{final_capital:,.2f}")
    print(f"Total P&L: Rs.{total_pnl:,.2f} ({pnl_pct:+.2f}%)")

    if not margin_df.empty and 'total_margin' in margin_df.columns:
        peak_margin = margin_df['total_margin'].max()
        print(f"Peak margin: Rs.{peak_margin:,.2f}")

    print("\n" + "=" * 60)
    print("Results saved in backtesting/reports/")
    print("=" * 60)

if __name__ == '__main__':
    run_backtest()
