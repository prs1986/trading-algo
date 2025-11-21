import pandas as pd
from strategy.survivor import SurvivorStrategy
from backtest.data_fetcher import DataFetcher

class BacktestEngine:
    def __init__(self, strategy, data):
        self.strategy = strategy
        self.data = data
        self.results = []
        self.trades = []

    def run(self):
        """
        Runs the backtest.
        """
        for index, tick in self.data.iterrows():
            self.strategy.on_ticks_update(tick)
            self.results.append({'datetime': index, 'pnl': self.strategy.get_pnl()})
            self.trades.extend(self.strategy.get_trades())

    def get_results(self):
        """
        Returns the backtest results.
        """
        return self.results

    def get_trades(self):
        """
        Returns the list of trades.
        """
        return self.trades

if __name__ == '__main__':
    # This is a placeholder for a proper backtest run
    # We will expand on this in the run.py script
    print("Backtest Engine")
