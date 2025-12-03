"""
Parameter Sweep for Survivor Strategy
Runs multiple backtests with different parameter combinations to find optimal settings.
"""

import yaml
import subprocess
import pandas as pd
from pathlib import Path
from datetime import datetime
import itertools

# Define parameter ranges to test
PARAM_GRID = {
    'pe_gap': [15, 20, 30, 40],
    'ce_gap': [15, 20, 30, 40],
    'pe_symbol_gap': [200, 250, 300, 350],
    'ce_symbol_gap': [200, 250, 300, 350],
    'pe_reset_gap': [60, 90, 120],
    'ce_reset_gap': [60, 90, 120],
    'loss_threshold_same_day': [0.40, 0.50, 0.60],
    'loss_threshold_multi_day': [0.25, 0.30, 0.35],
    'auto_buy_enabled': [True, False],
}

# Base configuration
BASE_CONFIG_PATH = Path('backtesting/config.yml')
RESULTS_DIR = Path('backtesting/parameter_sweep_results')
RESULTS_DIR.mkdir(exist_ok=True)

def load_base_config():
    """Load the base configuration"""
    with open(BASE_CONFIG_PATH, 'r') as f:
        return yaml.safe_load(f)

def save_config(config, path):
    """Save configuration to file"""
    with open(path, 'w') as f:
        yaml.dump(config, f, default_flow_style=False)

def run_backtest():
    """Run a single backtest"""
    try:
        result = subprocess.run(
            ['C:\\ProgramData\\anaconda3\\python.exe', '-m', 'backtesting.run'],
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout
        )
        return result.returncode == 0
    except Exception as e:
        print(f"Error running backtest: {e}")
        return False

def extract_results():
    """Extract key metrics from the latest backtest"""
    try:
        # Read trade log
        trade_log = pd.read_csv('backtesting/reports/trade_log.csv')

        # Calculate metrics
        total_trades = len(trade_log)
        final_pnl = trade_log['realized_pnl'].sum()
        final_cash = trade_log['cash_after'].iloc[-1] if len(trade_log) > 0 else 1_000_000
        total_pnl_pct = ((final_cash - 1_000_000) / 1_000_000) * 100

        # Win rate
        wins = (trade_log['realized_pnl'] > 0).sum()
        win_rate = wins / total_trades if total_trades > 0 else 0

        # Average win/loss
        avg_win = trade_log[trade_log['realized_pnl'] > 0]['realized_pnl'].mean() if wins > 0 else 0
        avg_loss = trade_log[trade_log['realized_pnl'] < 0]['realized_pnl'].mean() if (total_trades - wins) > 0 else 0

        return {
            'total_trades': total_trades,
            'final_cash': final_cash,
            'total_pnl': final_pnl,
            'total_pnl_pct': total_pnl_pct,
            'win_rate': win_rate,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'profit_factor': abs(avg_win / avg_loss) if avg_loss != 0 else 0
        }
    except Exception as e:
        print(f"Error extracting results: {e}")
        return None

def run_parameter_sweep(max_combinations=50):
    """
    Run parameter sweep with limited combinations.

    Args:
        max_combinations: Maximum number of parameter combinations to test
    """
    print("=" * 60)
    print("SURVIVOR STRATEGY PARAMETER SWEEP")
    print("=" * 60)
    print(f"Testing up to {max_combinations} parameter combinations...")
    print()

    # Load base config
    base_config = load_base_config()

    # Generate all parameter combinations
    param_names = list(PARAM_GRID.keys())
    param_values = list(PARAM_GRID.values())
    all_combinations = list(itertools.product(*param_values))

    # Limit combinations
    import random
    random.seed(42)
    if len(all_combinations) > max_combinations:
        combinations = random.sample(all_combinations, max_combinations)
    else:
        combinations = all_combinations

    print(f"Total possible combinations: {len(all_combinations)}")
    print(f"Testing {len(combinations)} combinations")
    print()

    # Store results
    results = []

    for i, param_combo in enumerate(combinations, 1):
        print(f"\n[{i}/{len(combinations)}] Testing configuration...")

        # Create config with current parameters
        config = base_config.copy()
        params = dict(zip(param_names, param_combo))
        config.update(params)

        # Save temporary config
        temp_config_path = BASE_CONFIG_PATH
        original_config = load_base_config()
        save_config(config, temp_config_path)

        # Run backtest
        success = run_backtest()

        if success:
            # Extract results
            metrics = extract_results()
            if metrics:
                result = {**params, **metrics}
                results.append(result)
                print(f"  P&L: {metrics['total_pnl_pct']:.2f}% | Trades: {metrics['total_trades']} | Win Rate: {metrics['win_rate']:.1%}")
            else:
                print("  Failed to extract results")
        else:
            print("  Backtest failed")

        # Restore original config
        save_config(original_config, temp_config_path)

    # Save results
    if results:
        results_df = pd.DataFrame(results)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        results_file = RESULTS_DIR / f'sweep_results_{timestamp}.csv'
        results_df.to_csv(results_file, index=False)

        print("\n" + "=" * 60)
        print("PARAMETER SWEEP COMPLETE")
        print("=" * 60)
        print(f"\nResults saved to: {results_file}")
        print(f"\nTop 5 configurations by P&L:")
        print(results_df.nlargest(5, 'total_pnl_pct')[['total_pnl_pct', 'total_trades', 'win_rate', 'pe_gap', 'ce_gap', 'auto_buy_enabled']])

        return results_df
    else:
        print("\nNo successful backtests completed")
        return None

if __name__ == '__main__':
    # Run sweep with limited combinations for faster execution
    results = run_parameter_sweep(max_combinations=20)
