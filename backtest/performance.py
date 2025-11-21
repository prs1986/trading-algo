import pandas as pd
import numpy as np

class PerformanceCalculator:
    def __init__(self, results, trades):
        self.results = pd.DataFrame(results)
        self.results['datetime'] = pd.to_datetime(self.results['datetime'])
        self.results = self.results.set_index('datetime')
        self.results['cumulative_pnl'] = self.results['pnl'].cumsum()
        self.trades = trades

    def calculate_net_profit(self):
        """
        Calculates the net profit.
        """
        return self.results['cumulative_pnl'].iloc[-1]

    def calculate_max_drawdown(self):
        """
        Calculates the maximum drawdown.
        """
        peak = self.results['cumulative_pnl'].expanding(min_periods=1).max()
        if peak.empty:
            return 0.0
        drawdown = self.results['cumulative_pnl'] - peak
        return drawdown.min()

    def calculate_sharpe_ratio(self, risk_free_rate=0.0):
        """
        Calculates the Sharpe ratio.
        """
        daily_returns = self.results['pnl'].resample('D').sum().pct_change().dropna()
        if len(daily_returns) < 2:
            return np.nan
        if daily_returns.std() == 0:
            return np.nan
        excess_returns = daily_returns - risk_free_rate
        return excess_returns.mean() / excess_returns.std() * np.sqrt(252)

    def calculate_win_loss_ratio(self):
        """
        Calculates the win/loss ratio.
        """
        if not self.trades:
            return 0.0

        wins = 0
        losses = 0
        for trade in self.trades:
            if trade['pnl'] > 0:
                wins += 1
            elif trade['pnl'] < 0:
                losses += 1

        if losses == 0:
            return np.inf
        return wins / losses

    def get_summary(self):
        """
        Returns a summary of the performance metrics.
        """
        return {
            'net_profit': self.calculate_net_profit(),
            'max_drawdown': self.calculate_max_drawdown(),
            'sharpe_ratio': self.calculate_sharpe_ratio(),
            'win_loss_ratio': self.calculate_win_loss_ratio()
        }

    def save_to_csv(self, filepath):
        """
        Saves the performance summary to a CSV file.
        """
        summary = self.get_summary()
        df = pd.DataFrame([summary])
        df.to_csv(filepath, index=False)

if __name__ == '__main__':
    # This is a placeholder for a proper performance calculation
    # We will expand on this in the run.py script
    print("Performance Calculator")
