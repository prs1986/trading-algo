import os
import pandas as pd
import numpy as np

class PerformanceReporter:
    def __init__(self, pnl_series, trade_log, config):
        self.pnl_series = pd.Series(pnl_series).dropna()
        self.trade_log = trade_log
        self.config = config

    def calculate_metrics(self):
        """Calculates all performance metrics."""
        metrics = {}

        # P&L Stats
        metrics['total_pnl'] = self.pnl_series.iloc[-1]
        daily_pnl = self.pnl_series.resample('D').last().ffill()
        daily_returns = daily_pnl.pct_change().dropna()

        # CAGR
        if len(self.pnl_series) > 0:
            days = (self.pnl_series.index[-1] - self.pnl_series.index[0]).days
            cagr = ((self.pnl_series.iloc[-1] / self.config['initial_cash']) ** (365.0 / days)) - 1 if days > 0 else 0
            metrics['cagr'] = cagr
        else:
            metrics['cagr'] = 0

        # Sharpe Ratio
        if daily_returns.std() > 0:
            metrics['sharpe_ratio'] = daily_returns.mean() / daily_returns.std() * np.sqrt(252)
        else:
            metrics['sharpe_ratio'] = 0

        # Max Drawdown
        cumulative_pnl = self.pnl_series + self.config['initial_cash']
        peak = cumulative_pnl.expanding(min_periods=1).max()
        drawdown = (cumulative_pnl - peak) / peak
        metrics['max_drawdown'] = drawdown.min()

        # Win/Loss Ratio
        if self.trade_log:
            wins = sum(1 for t in self.trade_log if t.get('pnl', 0) > 0)
            losses = sum(1 for t in self.trade_log if t.get('pnl', 0) < 0)
            metrics['win_loss_ratio'] = wins / losses if losses > 0 else np.inf
        else:
            metrics['win_loss_ratio'] = 0

        return metrics

    def generate_report(self):
        """Generates a summary report of the backtest."""
        metrics = self.calculate_metrics()

        report = "Backtest Performance Report\n"
        report += "="*30 + "\n"
        for key, value in metrics.items():
            report += f"{key.replace('_', ' ').title()}: {value:.2f}\n"
        report += "="*30 + "\n"

        print(report)

        # Save to CSV
        report_path = os.path.join('backtesting/reports', 'performance_summary.csv')
        pd.DataFrame([metrics]).to_csv(report_path, index=False)
