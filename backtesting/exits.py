"""
Exit logic and risk management for the Survivor strategy.

This module implements all exit conditions:
1. Expiry exit - close all positions before weekly expiry
2. Loss-based exits - close legs exceeding loss thresholds
3. Profit-taking exits - close profitable legs meeting criteria
4. Circuit breakers - stop trading on excessive losses
"""

from datetime import time, datetime, date, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass


@dataclass
class ExitSignal:
    """Represents an exit signal for a position"""
    symbol: str
    quantity: int  # quantity to close (negative for short positions)
    reason: str
    timestamp: datetime
    current_price: float
    entry_price: float
    pnl: float


class ExitManager:
    """Manages all exit logic for the Survivor strategy"""

    def __init__(self, config: Dict):
        self.config = config

        # Exit thresholds
        self.loss_threshold_same_day = config.get('loss_threshold_same_day', 0.50)  # 50%
        self.loss_threshold_multi_day = config.get('loss_threshold_multi_day', 0.30)  # 30%
        self.profit_threshold_premium = config.get('profit_threshold_premium', 20)  # ₹20
        self.profit_threshold_pct = config.get('profit_threshold_pct', 0.50)  # 50%

        # Circuit breaker
        self.circuit_breaker_loss_pct = config.get('circuit_breaker_loss_pct', 0.02)  # 2%
        self.circuit_breaker_active = False
        self.daily_start_capital = None

        # Time filters
        self.no_trade_last_minutes = config.get('no_trade_last_minutes', 15)
        self.expiry_exit_time = time(15, 25)  # Exit at 3:25 PM on expiry day

    def reset_daily_circuit_breaker(self, current_capital: float):
        """Reset circuit breaker at start of each day"""
        self.circuit_breaker_active = False
        self.daily_start_capital = current_capital

    def check_circuit_breaker(self, current_capital: float) -> bool:
        """
        Check if circuit breaker should be triggered.

        Returns:
            True if circuit breaker is active (stop trading)
        """
        if self.daily_start_capital is None:
            return False

        daily_loss = self.daily_start_capital - current_capital
        loss_pct = daily_loss / self.daily_start_capital

        if loss_pct >= self.circuit_breaker_loss_pct:
            self.circuit_breaker_active = True
            return True

        return self.circuit_breaker_active

    def should_allow_new_trades(self, timestamp: datetime) -> Tuple[bool, str]:
        """
        Check if new trades should be allowed at this time.

        Returns:
            (allowed, reason) tuple
        """
        current_time = timestamp.time()

        # Check circuit breaker
        if self.circuit_breaker_active:
            return False, "Circuit breaker active"

        # Check if in last N minutes of trading
        market_close = time(15, 30)
        # Ensure we don't trade in the last 15 minutes (15:15 onwards)
        cutoff_time = (datetime.combine(date.today(), market_close) - timedelta(minutes=self.no_trade_last_minutes)).time()
        if current_time >= cutoff_time:
            return False, f"Last {self.no_trade_last_minutes} minutes of trading"

        # Check if outside trading hours
        if current_time < time(9, 15) or current_time > market_close:
            return False, "Outside trading hours"

        return True, ""

    def check_expiry_exit(
        self,
        timestamp: datetime,
        expiry_date: date,
        positions: Dict
    ) -> List[ExitSignal]:
        """
        Check if positions should be closed due to expiry.

        Args:
            timestamp: Current timestamp
            expiry_date: Expiry date of the weekly options
            positions: Dict of current positions

        Returns:
            List of exit signals
        """
        exits = []

        # Check if it's expiry day and past exit time
        # Use >= to ensure we catch it at or after 15:25
        if timestamp.date() == expiry_date and timestamp.time() >= self.expiry_exit_time:
            for symbol, position in positions.items():
                if position['quantity'] != 0:
                    # Ensure we don't double exit if already in exits list
                    if any(e.symbol == symbol for e in exits):
                        continue

                    exits.append(ExitSignal(
                        symbol=symbol,
                        quantity=-position['quantity'],  # Close the position
                        reason=f"Expiry exit at {self.expiry_exit_time}",
                        timestamp=timestamp,
                        current_price=position.get('current_price', 0),
                        entry_price=position['avg_price'],
                        pnl=0  # Will be calculated by broker
                    ))

        return exits

    def check_loss_exit(
        self,
        timestamp: datetime,
        position: Dict,
        current_price: float,
        entry_timestamp: datetime
    ) -> Optional[ExitSignal]:
        """
        Check if a position should be closed due to loss threshold.

        Args:
            timestamp: Current timestamp
            position: Position dict with 'quantity', 'avg_price', 'symbol'
            current_price: Current market price
            entry_timestamp: When position was entered

        Returns:
            ExitSignal if position should be closed, None otherwise
        """
        if position['quantity'] == 0:
            return None

        # Ensure current_price is a scalar (not a Series)
        if hasattr(current_price, 'iloc'):
            current_price = float(current_price.iloc[0])
        elif hasattr(current_price, 'item'):
            current_price = float(current_price.item())
        else:
            current_price = float(current_price)

        entry_price = position['avg_price']

        # For short positions, loss occurs when price increases
        # Calculate loss as percentage of entry premium
        if position['quantity'] < 0:  # Short position
            price_change = current_price - entry_price
            loss_pct = price_change / entry_price if entry_price > 0 else 0
        else:  # Long position (for auto-buy variant)
            price_change = entry_price - current_price
            loss_pct = price_change / entry_price if entry_price > 0 else 0

        # Determine if same-day or multi-day position
        is_same_day = timestamp.date() == entry_timestamp.date()
        threshold = self.loss_threshold_same_day if is_same_day else self.loss_threshold_multi_day

        if loss_pct >= threshold:
            pnl = -price_change * abs(position['quantity'])
            return ExitSignal(
                symbol=position['symbol'],
                quantity=-position['quantity'],
                reason=f"Loss exit: {loss_pct:.1%} (threshold: {threshold:.1%}, {'same-day' if is_same_day else 'multi-day'})",
                timestamp=timestamp,
                current_price=current_price,
                entry_price=entry_price,
                pnl=pnl
            )

        return None

    def check_profit_exit(
        self,
        timestamp: datetime,
        position: Dict,
        current_price: float
    ) -> Optional[ExitSignal]:
        """
        Check if a position should be closed to take profit.

        For short options:
        - Close if premium has decayed below threshold (e.g., ₹20)
        - AND at least 50% of max profit is realized

        Args:
            timestamp: Current timestamp
            position: Position dict
            current_price: Current market price

        Returns:
            ExitSignal if position should be closed, None otherwise
        """
        if position['quantity'] == 0:
            return None

        # Ensure current_price is a scalar (not a Series)
        if hasattr(current_price, 'iloc'):
            current_price = float(current_price.iloc[0])
        elif hasattr(current_price, 'item'):
            current_price = float(current_price.item())
        else:
            current_price = float(current_price)

        entry_price = position['avg_price']

        # Only for short positions (option sellers)
        if position['quantity'] < 0:
            # Check if current premium is below threshold
            if current_price <= self.profit_threshold_premium:
                # Check if profit is at least 50% of max possible
                max_profit = entry_price  # Max profit is full premium decay to 0
                current_profit = entry_price - current_price
                profit_pct = current_profit / max_profit if max_profit > 0 else 0

                if profit_pct >= self.profit_threshold_pct:
                    pnl = current_profit * abs(position['quantity'])
                    return ExitSignal(
                        symbol=position['symbol'],
                        quantity=-position['quantity'],
                        reason=f"Profit exit: premium Rs.{current_price:.0f} (threshold: Rs.{self.profit_threshold_premium}), profit: {profit_pct:.1%}",
                        timestamp=timestamp,
                        current_price=current_price,
                        entry_price=entry_price,
                        pnl=pnl
                    )

        return None

    def check_all_exits(
        self,
        timestamp: datetime,
        expiry_date: date,
        positions: Dict,
        current_prices: Dict[str, float],
        entry_timestamps: Dict[str, datetime]
    ) -> List[ExitSignal]:
        """
        Check all exit conditions for all positions.

        Args:
            timestamp: Current timestamp
            expiry_date: Expiry date
            positions: Dict of positions {symbol: position_dict}
            current_prices: Dict of current prices {symbol: price}
            entry_timestamps: Dict of entry times {symbol: timestamp}

        Returns:
            List of exit signals
        """
        exits = []

        # 1. Check expiry exits (takes precedence)
        expiry_exits = self.check_expiry_exit(timestamp, expiry_date, positions)
        if expiry_exits:
            return expiry_exits  # Exit all positions on expiry

        # 2. Check individual position exits
        for symbol, position in positions.items():
            if position['quantity'] == 0:
                continue

            current_price = current_prices.get(symbol)
            if current_price is None:
                continue

            entry_time = entry_timestamps.get(symbol, timestamp)

            # Check loss exit first (higher priority)
            loss_exit = self.check_loss_exit(timestamp, position, current_price, entry_time)
            if loss_exit:
                exits.append(loss_exit)
                continue

            # Check profit exit
            profit_exit = self.check_profit_exit(timestamp, position, current_price)
            if profit_exit:
                exits.append(profit_exit)

        return exits
