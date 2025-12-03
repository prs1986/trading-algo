"""
Strategy Performance Analyzer
Analyzes backtest results and generates detailed performance reports.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import matplotlib.pyplot as plt
from datetime import datetime

class PerformanceAnalyzer:
    """Analyze strategy performance from backtest results"""

    def __init__(self, trade_log_path='backtesting/reports/trade_log.csv',
                 pnl_history_path='backtesting/reports/pnl_history.csv'):
        self.trade_log = pd.read_csv(trade_log_path)
        self.trade_log['timestamp'] = pd.to_datetime(self.trade_log['timestamp'])

        try:
            self.pnl_history = pd.read_csv(pnl_history_path)
            self.pnl_history['timestamp'] = pd.to_datetime(self.pnl_history['timestamp'])
        except:
            self.pnl_history = None

    def calculate_metrics(self):
        """Calculate comprehensive performance metrics"""
        metrics = {}

        # Basic metrics
        metrics['total_trades'] = len(self.trade_log)
        metrics['final_cash'] = self.trade_log['cash_after'].iloc[-1]
        metrics['initial_cash'] = 1_000_000
        metrics['total_pnl'] = metrics['final_cash'] - metrics['initial_cash']
        metrics['total_pnl_pct'] = (metrics['total_pnl'] / metrics['initial_cash']) * 100

        # Win/Loss metrics
        wins = self.trade_log[self.trade_log['realized_pnl'] > 0]
        losses = self.trade_log[self.trade_log['realized_pnl'] < 0]

        metrics['num_wins'] = len(wins)
        metrics['num_losses'] = len(losses)
        metrics['win_rate'] = metrics['num_wins'] / metrics['total_trades'] if metrics['total_trades'] > 0 else 0

        metrics['avg_win'] = wins['realized_pnl'].mean() if len(wins) > 0 else 0
        metrics['avg_loss'] = losses['realized_pnl'].mean() if len(losses) > 0 else 0
        metrics['largest_win'] = wins['realized_pnl'].max() if len(wins) > 0 else 0
        metrics['largest_loss'] = losses['realized_pnl'].min() if len(losses) > 0 else 0

        metrics['profit_factor'] = abs(wins['realized_pnl'].sum() / losses['realized_pnl'].sum()) if len(losses) > 0 else float('inf')

        # Drawdown analysis
        cumulative_pnl = self.trade_log['realized_pnl'].cumsum()
        running_max = cumulative_pnl.expanding().max()
        drawdown = cumulative_pnl - running_max

        metrics['max_drawdown'] = drawdown.min()
        metrics['max_drawdown_pct'] = (metrics['max_drawdown'] / metrics['initial_cash']) * 100

        # Trade distribution
        metrics['avg_trade_pnl'] = self.trade_log['realized_pnl'].mean()
        metrics['median_trade_pnl'] = self.trade_log['realized_pnl'].median()
        metrics['std_trade_pnl'] = self.trade_log['realized_pnl'].std()

        # Cost analysis
        metrics['total_costs'] = self.trade_log['total_cost'].sum()
        metrics['avg_cost_per_trade'] = metrics['total_costs'] / metrics['total_trades']

        return metrics

    def analyze_by_option_type(self):
        """Analyze performance by option type (CE vs PE)"""
        ce_trades = self.trade_log[self.trade_log['symbol'].str.contains('_CE')]
        pe_trades = self.trade_log[self.trade_log['symbol'].str.contains('_PE')]

        analysis = {
            'CE': {
                'count': len(ce_trades),
                'total_pnl': ce_trades['realized_pnl'].sum(),
                'avg_pnl': ce_trades['realized_pnl'].mean(),
                'win_rate': (ce_trades['realized_pnl'] > 0).sum() / len(ce_trades) if len(ce_trades) > 0 else 0
            },
            'PE': {
                'count': len(pe_trades),
                'total_pnl': pe_trades['realized_pnl'].sum(),
                'avg_pnl': pe_trades['realized_pnl'].mean(),
                'win_rate': (pe_trades['realized_pnl'] > 0).sum() / len(pe_trades) if len(pe_trades) > 0 else 0
            }
        }

        return analysis

    def analyze_by_exit_reason(self):
        """Analyze performance by exit reason"""
        exit_analysis = self.trade_log.groupby('reason').agg({
            'realized_pnl': ['count', 'sum', 'mean'],
            'total_cost': 'sum'
        }).round(2)

        return exit_analysis

    def analyze_daily_performance(self):
        """Analyze performance by day of week"""
        self.trade_log['day_of_week'] = self.trade_log['timestamp'].dt.day_name()

        daily_analysis = self.trade_log.groupby('day_of_week').agg({
            'realized_pnl': ['count', 'sum', 'mean'],
        }).round(2)

        return daily_analysis

    def print_report(self):
        """Print comprehensive performance report"""
        metrics = self.calculate_metrics()
        option_analysis = self.analyze_by_option_type()
        exit_analysis = self.analyze_by_exit_reason()
        daily_analysis = self.analyze_daily_performance()

        print("=" * 70)
        print("SURVIVOR STRATEGY PERFORMANCE ANALYSIS")
        print("=" * 70)

        print("\n[OVERALL PERFORMANCE]")
        print("-" * 70)
        print(f"Total Trades:        {metrics['total_trades']}")
        print(f"Win Rate:            {metrics['win_rate']:.1%}")
        print(f"Total P&L:           Rs.{metrics['total_pnl']:,.2f} ({metrics['total_pnl_pct']:.2f}%)")
        print(f"Final Capital:       Rs.{metrics['final_cash']:,.2f}")

        print("\n[WIN/LOSS ANALYSIS]")
        print("-" * 70)
        print(f"Number of Wins:      {metrics['num_wins']}")
        print(f"Number of Losses:    {metrics['num_losses']}")
        print(f"Average Win:         Rs.{metrics['avg_win']:,.2f}")
        print(f"Average Loss:        Rs.{metrics['avg_loss']:,.2f}")
        print(f"Largest Win:         Rs.{metrics['largest_win']:,.2f}")
        print(f"Largest Loss:        Rs.{metrics['largest_loss']:,.2f}")
        print(f"Profit Factor:       {metrics['profit_factor']:.2f}")

        print("\n[RISK METRICS]")
        print("-" * 70)
        print(f"Max Drawdown:        Rs.{metrics['max_drawdown']:,.2f} ({metrics['max_drawdown_pct']:.2f}%)")
        print(f"Avg Trade P&L:       Rs.{metrics['avg_trade_pnl']:,.2f}")
        print(f"Median Trade P&L:    Rs.{metrics['median_trade_pnl']:,.2f}")
        print(f"Std Dev Trade P&L:   Rs.{metrics['std_trade_pnl']:,.2f}")

        print("\n[COST ANALYSIS]")
        print("-" * 70)
        print(f"Total Costs:         Rs.{metrics['total_costs']:,.2f}")
        print(f"Avg Cost/Trade:      Rs.{metrics['avg_cost_per_trade']:,.2f}")

        print("\n[CE vs PE PERFORMANCE]")
        print("-" * 70)
        for opt_type, data in option_analysis.items():
            print(f"\n{opt_type} Options:")
            print(f"  Trades:     {data['count']}")
            print(f"  Total P&L:  Rs.{data['total_pnl']:,.2f}")
            print(f"  Avg P&L:    Rs.{data['avg_pnl']:,.2f}")
            print(f"  Win Rate:   {data['win_rate']:.1%}")

        print("\n[DAILY PERFORMANCE]")
        print("-" * 70)
        print(daily_analysis)

        print("\n[EXIT REASON ANALYSIS]")
        print("-" * 70)
        print(exit_analysis)

        print("\n" + "=" * 70)

if __name__ == '__main__':
    analyzer = PerformanceAnalyzer()
    analyzer.print_report()
