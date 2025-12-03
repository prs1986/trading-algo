from collections import defaultdict
from datetime import datetime
import pandas as pd
from typing import Optional, Dict

from backtesting.costs import CostCalculator, MarginCalculator


class SimulationBroker:
    """
    Enhanced simulation broker with realistic costs and margin tracking.
    """

    def __init__(self, data_handler, config):
        self.data_handler = data_handler
        self.config = config
        self.cash = self.config.get('initial_cash', 1_000_000)
        self.initial_cash = self.cash

        # Position tracking
        self.positions = defaultdict(lambda: {
            'quantity': 0,
            'avg_price': 0,
            'symbol': '',
            'entry_timestamp': None,
            'current_price': 0
        })

        # Trade logging
        self.trade_log = []
        self.pnl_history = {}
        self.margin_history = {}

        # Cost and margin calculators
        self.cost_calc = CostCalculator(config)
        self.margin_calc = MarginCalculator(config)

        # Track entry timestamps for exit logic
        self.entry_timestamps = {}

    def get_current_capital(self) -> float:
        """Get current total capital (cash + unrealized P&L)"""
        return self.cash + self.get_unrealized_pnl()

    def get_unrealized_pnl(self) -> float:
        """Get current unrealized P&L across all positions"""
        pnl = 0
        for symbol, position in self.positions.items():
            if position['quantity'] != 0:
                pnl += (position['current_price'] - position['avg_price']) * position['quantity']
        return pnl

    def close_all_positions(self, timestamp, reason="Manual close"):
        """
        Closes all open positions at the given timestamp.
        """
        for symbol, position in list(self.positions.items()):
            if position['quantity'] != 0:
                self.place_order(
                    symbol=symbol,
                    quantity=-position['quantity'],
                    timestamp=timestamp,
                    reason=reason
                )

    def get_market_price(self, symbol: str, timestamp: datetime) -> Optional[float]:
        """
        Gets the market price for a symbol at a given timestamp.
        For options, this would involve a lookup in the data_handler.
        """
        parts = symbol.split('_')
        if len(parts) == 4:  # NIFTY_YYYYMMDD_STRIKE_CE/PE
            expiry_date = pd.to_datetime(parts[1]).date()
            strike_price = int(parts[2])
            option_type = parts[3]
            option_data = self.data_handler.get_option_data(
                timestamp.date(), expiry_date, strike_price, option_type
            )
            if option_data is not None and timestamp in option_data.index:
                return option_data.loc[timestamp]['close']

        # DO NOT fallback to spot data for options!
        # This was causing the massive loss bug where option price = spot price (~21000)
        # If option data is missing, return None
        return None

    def place_order(
        self,
        symbol: str,
        quantity: int,
        timestamp: datetime,
        order_type: str = 'market',
        price: Optional[float] = None,
        reason: str = "Strategy signal"
    ) -> bool:
        """
        Simulates placing an order with realistic costs.

        Returns:
            True if order was executed, False otherwise
        """
        if quantity == 0:
            return False

        # Get market price
        if order_type == 'market':
            market_price = self.get_market_price(symbol, timestamp)
            if market_price is None:
                return False

            # Apply slippage
            is_buy = quantity > 0
            execution_price = self.cost_calc.get_execution_price_with_slippage(
                market_price, is_buy
            )
        else:
            execution_price = price

        # Calculate costs
        is_buy = quantity > 0
        num_lots = abs(quantity)
        trade_cost = self.cost_calc.calculate_trade_cost(
            premium=execution_price,
            quantity=num_lots,
            is_buy=is_buy
        )

        # Calculate contract value
        lot_size = self.cost_calc.LOT_SIZE
        contract_value = execution_price * quantity * lot_size

        # Update cash (deduct cost + transaction costs)
        self.cash -= contract_value
        self.cash -= trade_cost.total

        # Update positions
        current_quantity = self.positions[symbol]['quantity']
        current_avg_price = self.positions[symbol]['avg_price']
        new_quantity = current_quantity + quantity

        # Calculate realized P&L if closing/reducing position
        realized_pnl = 0
        if current_quantity != 0 and (
            (current_quantity > 0 and quantity < 0) or
            (current_quantity < 0 and quantity > 0)
        ):
            # Closing or reducing position
            closed_qty = min(abs(current_quantity), abs(quantity))
            realized_pnl = (execution_price - current_avg_price) * closed_qty
            if current_quantity < 0:
                realized_pnl = -realized_pnl

        if new_quantity == 0:
            # Position fully closed
            self.positions.pop(symbol, None)
            self.entry_timestamps.pop(symbol, None)
        else:
            # Update position
            if abs(new_quantity) > abs(current_quantity):
                # Adding to position - update average price
                new_avg_price = (
                    (current_avg_price * current_quantity + execution_price * quantity) /
                    new_quantity
                )
            else:
                # Reducing position - keep same average
                new_avg_price = current_avg_price

            self.positions[symbol]['quantity'] = new_quantity
            self.positions[symbol]['avg_price'] = new_avg_price
            self.positions[symbol]['symbol'] = symbol
            self.positions[symbol]['current_price'] = execution_price

            # Track entry timestamp for new positions
            if symbol not in self.entry_timestamps:
                self.entry_timestamps[symbol] = timestamp

        # Log the trade
        self.trade_log.append({
            'timestamp': timestamp,
            'symbol': symbol,
            'quantity': quantity,
            'price': execution_price,
            'contract_value': contract_value,
            'brokerage': trade_cost.brokerage,
            'stt': trade_cost.stt,
            'exchange_fee': trade_cost.exchange_fee,
            'gst': trade_cost.gst,
            'slippage': trade_cost.slippage,
            'total_cost': trade_cost.total,
            'realized_pnl': realized_pnl,
            'reason': reason,
            'cash_after': self.cash
        })

        return True

    def update_positions(self, timestamp: datetime, spot_price: float):
        """
        Update current prices for all positions and calculate margin.

        Args:
            timestamp: Current timestamp
            spot_price: Current NIFTY spot price
        """
        for symbol, position in self.positions.items():
            if position['quantity'] != 0:
                current_price = self.get_market_price(symbol, timestamp)
                if current_price is not None:
                    position['current_price'] = current_price

        # Calculate margin requirement
        margin_info = self.margin_calc.calculate_portfolio_margin(
            spot_price, self.positions
        )
        self.margin_history[timestamp] = margin_info

    def get_pnl(self, timestamp: datetime) -> float:
        """
        Calculates the mark-to-market P&L of the portfolio.
        """
        mtm_pnl = 0
        for symbol, position in self.positions.items():
            if position['quantity'] != 0:
                current_price = position.get('current_price', 0)
                if current_price > 0:
                    mtm_pnl += (current_price - position['avg_price']) * position['quantity']

        self.pnl_history[timestamp] = mtm_pnl
        return mtm_pnl

    def get_positions_dict(self) -> Dict:
        """Get current positions as a regular dict"""
        return dict(self.positions)

    def get_entry_timestamps(self) -> Dict:
        """Get entry timestamps for all positions"""
        return self.entry_timestamps.copy()

    def get_current_prices(self) -> Dict[str, float]:
        """Get current prices for all positions"""
        return {
            symbol: pos['current_price']
            for symbol, pos in self.positions.items()
            if pos['quantity'] != 0
        }

    def get_trade_log_df(self) -> pd.DataFrame:
        """Get trade log as a DataFrame"""
        if not self.trade_log:
            return pd.DataFrame()
        return pd.DataFrame(self.trade_log)

    def get_margin_usage_df(self) -> pd.DataFrame:
        """Get margin usage history as a DataFrame"""
        if not self.margin_history:
            return pd.DataFrame()

        df = pd.DataFrame.from_dict(self.margin_history, orient='index')
        df.index.name = 'timestamp'
        return df
