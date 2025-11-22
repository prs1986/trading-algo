from collections import defaultdict
import pandas as pd

class SimulationBroker:
    def __init__(self, data_handler, config):
        self.data_handler = data_handler
        self.config = config
        self.cash = self.config.get('initial_cash', 1_000_000)
        self.positions = defaultdict(lambda: {'quantity': 0, 'avg_price': 0})
        self.trade_log = []
        self.pnl_history = {}

    def close_all_positions(self, timestamp):
        """
        Closes all open positions at the given timestamp.
        """
        for symbol, position in list(self.positions.items()):
            self.place_order(symbol, -position['quantity'], timestamp)

    def get_market_price(self, symbol, timestamp):
        """
        Gets the market price for a symbol at a given timestamp.
        For options, this would involve a lookup in the data_handler.
        """
        parts = symbol.split('_')
        if len(parts) == 4: # NIFTY_YYYYMMDD_STRIKE_CE/PE
            expiry_date = pd.to_datetime(parts[1]).date()
            strike_price = int(parts[2])
            option_type = parts[3]
            option_data = self.data_handler.get_option_data(timestamp.date(), expiry_date, strike_price, option_type)
            if option_data is not None and timestamp in option_data.index:
                return option_data.loc[timestamp]['close']

        # Fallback to spot data for the index or if option data is not found
        try:
            return self.data_handler.get_spot_data().loc[timestamp]['close']
        except KeyError:
            return None

    def place_order(self, symbol, quantity, timestamp, order_type='market', price=None):
        """
        Simulates placing an order.
        """
        if order_type == 'market':
            execution_price = self.get_market_price(symbol, timestamp)
            if execution_price is None:
                return
        else:
            execution_price = price

        cost = execution_price * quantity
        self.cash -= cost

        # Apply transaction costs
        transaction_cost = self.config.get('transaction_cost_bps', 0.001) * abs(cost)
        self.cash -= transaction_cost

        # Update positions
        current_quantity = self.positions[symbol]['quantity']
        current_avg_price = self.positions[symbol]['avg_price']
        new_quantity = current_quantity + quantity
        if new_quantity == 0:
            self.positions.pop(symbol)
        else:
            new_avg_price = (current_avg_price * current_quantity + execution_price * quantity) / new_quantity
            self.positions[symbol]['quantity'] = new_quantity
            self.positions[symbol]['avg_price'] = new_avg_price

        self.trade_log.append({
            'timestamp': timestamp,
            'symbol': symbol,
            'quantity': quantity,
            'price': execution_price,
            'cost': cost,
            'transaction_cost': transaction_cost
        })

    def get_pnl(self, timestamp):
        """
        Calculates the mark-to-market P&L of the portfolio.
        """
        mtm_pnl = 0
        for symbol, position in self.positions.items():
            current_price = self.get_market_price(symbol, timestamp)
            if current_price is not None:
                mtm_pnl += (current_price - position['avg_price']) * position['quantity']

        self.pnl_history[timestamp] = mtm_pnl
        return mtm_pnl
