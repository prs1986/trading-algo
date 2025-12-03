from collections import defaultdict
from datetime import time, date

from backtesting.exits import ExitManager


class SurvivorStrategy:
    """
    Enhanced Survivor strategy with comprehensive exit logic and risk management.
    """

    def __init__(self, broker, data_handler, utils, config):
        self.broker = broker
        self.data_handler = data_handler
        self.utils = utils
        self.config = config

        # Strategy state
        self.nifty_pe_last_value = 0
        self.nifty_ce_last_value = 0
        self.pe_sold_flag = False
        self.ce_sold_flag = False
        self.last_pe_trigger_high = 0
        self.last_ce_trigger_low = float('inf')
        self.last_initiation_date = None
        self.current_expiry = None
        self.last_date = None

        # Exit manager
        self.exit_manager = ExitManager(config)

        # Minimum premium threshold
        self.min_premium = config.get('min_premium', 15)  # ₹15

        # Active trading days (Mon=0, Tue=1, Wed=2)
        self.active_days = config.get('active_days', [0, 1, 2])

        # Position limits
        self.max_pe_positions = config.get('max_pe_positions', 4)
        self.max_ce_positions = config.get('max_ce_positions', 4)

    def _count_positions(self, option_type):
        """
        Count current number of positions for given option type.

        Args:
            option_type: 'CE' or 'PE'

        Returns:
            Number of open positions of that type
        """
        positions = self.broker.get_positions_dict()
        count = 0
        for symbol, pos in positions.items():
            if pos['quantity'] != 0 and symbol.endswith(f"_{option_type}"):
                count += 1
        return count

    def on_bar(self, timestamp, spot_price):
        """
        Main strategy logic executed on each bar of NIFTY 50 spot data.
        """
        # Update positions with current prices
        self.broker.update_positions(timestamp, spot_price)

        # Reset circuit breaker at start of each day
        if self.last_date is None or timestamp.date() != self.last_date:
            self.exit_manager.reset_daily_circuit_breaker(
                self.broker.get_current_capital()
            )
            self.last_date = timestamp.date()

        # 1. Time Filters
        current_time = timestamp.time()
        # Ignore first 2 minutes (start at 9:17)
        if current_time < time(9, 17) or current_time > time(15, 30):
            return

        # Get current expiry
        expiry_date = self.utils.get_weekly_expiry(timestamp.date())

        # 2. Check exits first (highest priority)
        self._check_and_execute_exits(timestamp, expiry_date, spot_price)

        # 3. Initiate Base Strangle (Daily)
        # Check if we have already initiated today
        if self.last_initiation_date != timestamp.date():
            # Check position limits before initiating
            current_pe = self._count_positions('PE')
            current_ce = self._count_positions('CE')

            if (current_pe < self.max_pe_positions and
                current_ce < self.max_ce_positions):

                # Check if current time is suitable (e.g., morning)
                # Default to 9:17 or shortly after
                if timestamp.time() >= time(9, 17):
                    self._initiate_base_strangle(timestamp, spot_price, expiry_date)
                    self.last_initiation_date = timestamp.date()
                    self.current_expiry = expiry_date

        # Reset survivor state for new week (after expiry)
        if self.current_expiry and timestamp.date() > self.current_expiry:
            self.current_expiry = None
            # Reset survivor state for new week
            self.pe_sold_flag = False
            self.ce_sold_flag = False
            self.last_pe_trigger_high = 0
            self.last_ce_trigger_low = float('inf')

        # 4. Check if new trades are allowed
        allowed, reason = self.exit_manager.should_allow_new_trades(timestamp)
        if not allowed:
            return

        # Only trade on active days (Mon-Wed by default)
        if timestamp.weekday() not in self.active_days:
            return

        # 5. Survivor Adjustment Logic
        # Dynamic boundaries: if pe_start/ce_start are null, use spot price
        # This makes the strategy work across different NIFTY levels
        pe_boundary = self.config.get('pe_start')
        if pe_boundary is None:
            # Use spot + offset (default 0 = always active)
            pe_offset = self.config.get('pe_start_offset', 0)
            pe_boundary = spot_price + pe_offset

        ce_boundary = self.config.get('ce_start')
        if ce_boundary is None:
            # Use spot + offset (default 0 = always active)
            ce_offset = self.config.get('ce_start_offset', 0)
            ce_boundary = spot_price + ce_offset

        # Uptrend Logic (PE sells) - only if above resistance
        if spot_price > pe_boundary:
            if (spot_price > self.nifty_pe_last_value and
                (spot_price - self.nifty_pe_last_value) >= self.config['pe_gap']):
                self._handle_pe_sell(timestamp, spot_price, expiry_date)
                self.last_pe_trigger_high = max(self.last_pe_trigger_high, spot_price)

        # Downtrend Logic (CE sells) - only if below support
        if spot_price < ce_boundary:
            if (spot_price < self.nifty_ce_last_value and
                (self.nifty_ce_last_value - spot_price) >= self.config['ce_gap']):
                self._handle_ce_sell(timestamp, spot_price, expiry_date)
                self.last_ce_trigger_low = min(self.last_ce_trigger_low, spot_price)

        # 6. Reset Logic
        if self.pe_sold_flag and spot_price <= (self.last_pe_trigger_high - self.config['pe_reset_gap']):
            self.nifty_pe_last_value = spot_price + self.config.get('reset_buffer', 10)
            print(f"{timestamp}: PE trigger reset to {self.nifty_pe_last_value:.0f} (reversal from {self.last_pe_trigger_high:.0f})")


        if self.ce_sold_flag and spot_price >= (self.last_ce_trigger_low + self.config['ce_reset_gap']):
            self.nifty_ce_last_value = spot_price - self.config.get('reset_buffer', 10)
            print(f"{timestamp}: CE trigger reset to {self.nifty_ce_last_value:.0f} (reversal from {self.last_ce_trigger_low:.0f})")

    def _check_and_execute_exits(self, timestamp, expiry_date: date, spot_price: float):
        """Check all exit conditions and execute exits"""
        positions = self.broker.get_positions_dict()
        current_prices = self.broker.get_current_prices()
        entry_timestamps = self.broker.get_entry_timestamps()

        # Check all exits
        exit_signals = self.exit_manager.check_all_exits(
            timestamp=timestamp,
            expiry_date=expiry_date,
            positions=positions,
            current_prices=current_prices,
            entry_timestamps=entry_timestamps
        )

        # Execute exits
        for exit_signal in exit_signals:
            print(f"{timestamp}: EXIT - {exit_signal.reason} - {exit_signal.symbol}")
            self.broker.place_order(
                symbol=exit_signal.symbol,
                quantity=exit_signal.quantity,
                timestamp=timestamp,
                reason=exit_signal.reason
            )

    def _initiate_base_strangle(self, timestamp, spot_price, expiry):
        """Initiate the base weekly strangle"""
        print(f"{timestamp}: Initiating base strangle at spot {spot_price:.0f}, expiry {expiry}")

        # Sell CE
        ce_strike = self.utils.round_to_valid_strike(spot_price + 300)
        ce_symbol = f"NIFTY_{expiry.strftime('%Y%m%d')}_{ce_strike}_CE"

        # Check premium (would need real data)
        # For now, assume premium is acceptable
        self.broker.place_order(
            symbol=ce_symbol,
            quantity=-self.config['base_strangle_qty'],
            timestamp=timestamp,
            reason="Base strangle CE"
        )

        # Sell PE
        pe_strike = self.utils.round_to_valid_strike(spot_price - 300)
        pe_symbol = f"NIFTY_{expiry.strftime('%Y%m%d')}_{pe_strike}_PE"

        self.broker.place_order(
            symbol=pe_symbol,
            quantity=-self.config['base_strangle_qty'],
            timestamp=timestamp,
            reason="Base strangle PE"
        )

        # Initialize Survivor boundaries dynamically
        # If pe_start/ce_start are null, use spot price (always active)
        pe_start_config = self.config.get('pe_start')
        if pe_start_config is None:
            pe_offset = self.config.get('pe_start_offset', 0)
            self.nifty_pe_last_value = spot_price + pe_offset
        else:
            self.nifty_pe_last_value = pe_start_config

        ce_start_config = self.config.get('ce_start')
        if ce_start_config is None:
            ce_offset = self.config.get('ce_start_offset', 0)
            self.nifty_ce_last_value = spot_price + ce_offset
        else:
            self.nifty_ce_last_value = ce_start_config

        print(f"  PE boundary: {self.nifty_pe_last_value:.0f}, CE boundary: {self.nifty_ce_last_value:.0f}")

    def _handle_pe_sell(self, timestamp, spot_price, expiry):
        """Handle PE sell trigger in uptrend"""
        # Auto-buy logic: check if we should close any existing PE positions first
        if self.config.get('auto_buy_enabled', False):
            self._check_auto_buy('PE', timestamp)

        # Check position limit
        current_pe_positions = self._count_positions('PE')
        if current_pe_positions >= self.max_pe_positions:
            print(f"{timestamp}: PE sell skipped - max positions reached ({current_pe_positions}/{self.max_pe_positions})")
            return

        # Calculate initial strike
        strike = self.utils.round_to_valid_strike(spot_price - self.config['pe_symbol_gap'])

        # Strike adjustment: ensure premium >= min_premium
        # Move strike closer to ATM if needed
        max_attempts = 10
        attempt = 0
        final_strike = strike

        while attempt < max_attempts:
            symbol = f"NIFTY_{expiry.strftime('%Y%m%d')}_{final_strike}_PE"
            premium = self.broker.get_market_price(symbol, timestamp)

            if premium is None:
                # No data available, use original strike
                print(f"{timestamp}: No premium data for {symbol}, using original strike")
                break

            if premium >= self.min_premium:
                # Premium is acceptable
                break

            # Move strike closer to ATM (increase strike for PE)
            print(f"{timestamp}: Premium {premium:.2f} < {self.min_premium}, adjusting strike from {final_strike}")
            final_strike = self.utils.round_to_valid_strike(final_strike + 50)

            # Don't go above spot (ATM)
            if final_strike >= spot_price:
                print(f"{timestamp}: Strike reached ATM, using {final_strike}")
                break

            attempt += 1

        symbol = f"NIFTY_{expiry.strftime('%Y%m%d')}_{final_strike}_PE"

        # Final check: ensure we have data for this symbol
        final_premium = self.broker.get_market_price(symbol, timestamp)
        if final_premium is None:
            print(f"{timestamp}: [SKIP] No data available for {symbol}, skipping trade")
            return

        print(f"{timestamp}: Survivor PE sell at strike {final_strike} (spot: {spot_price:.0f}) [Position {current_pe_positions + 1}/{self.max_pe_positions}]")

        success = self.broker.place_order(
            symbol=symbol,
            quantity=-self.config['pe_qty'],
            timestamp=timestamp,
            reason=f"Survivor PE (spot {spot_price:.0f})"
        )

        if success:
            self.nifty_pe_last_value = spot_price
            self.pe_sold_flag = True

    def _handle_ce_sell(self, timestamp, spot_price, expiry):
        """Handle CE sell trigger in downtrend"""
        # Auto-buy logic: check if we should close any existing CE positions first
        if self.config.get('auto_buy_enabled', False):
            self._check_auto_buy('CE', timestamp)

        # Check position limit
        current_ce_positions = self._count_positions('CE')
        if current_ce_positions >= self.max_ce_positions:
            print(f"{timestamp}: CE sell skipped - max positions reached ({current_ce_positions}/{self.max_ce_positions})")
            return

        # Calculate initial strike
        strike = self.utils.round_to_valid_strike(spot_price + self.config['ce_symbol_gap'])

        # Strike adjustment: ensure premium >= min_premium
        # Move strike closer to ATM if needed
        max_attempts = 10
        attempt = 0
        final_strike = strike

        while attempt < max_attempts:
            symbol = f"NIFTY_{expiry.strftime('%Y%m%d')}_{final_strike}_CE"
            premium = self.broker.get_market_price(symbol, timestamp)

            if premium is None:
                # No data available, use original strike
                print(f"{timestamp}: No premium data for {symbol}, using original strike")
                break

            if premium >= self.min_premium:
                # Premium is acceptable
                break

            # Move strike closer to ATM (decrease strike for CE)
            print(f"{timestamp}: Premium {premium:.2f} < {self.min_premium}, adjusting strike from {final_strike}")
            final_strike = self.utils.round_to_valid_strike(final_strike - 50)

            # Don't go below spot (ATM)
            if final_strike <= spot_price:
                print(f"{timestamp}: Strike reached ATM, using {final_strike}")
                break

            attempt += 1

        symbol = f"NIFTY_{expiry.strftime('%Y%m%d')}_{final_strike}_CE"

        # Final check: ensure we have data for this symbol
        final_premium = self.broker.get_market_price(symbol, timestamp)
        if final_premium is None:
            print(f"{timestamp}: [SKIP] No data available for {symbol}, skipping trade")
            return

        print(f"{timestamp}: Survivor CE sell at strike {final_strike} (spot: {spot_price:.0f}) [Position {current_ce_positions + 1}/{self.max_ce_positions}]")

        success = self.broker.place_order(
            symbol=symbol,
            quantity=-self.config['ce_qty'],
            timestamp=timestamp,
            reason=f"Survivor CE (spot {spot_price:.0f})"
        )

        if success:
            self.nifty_ce_last_value = spot_price
            self.ce_sold_flag = True

    def _check_auto_buy(self, option_type, timestamp):
        """Check if any existing positions should be bought back before selling new ones"""
        positions = self.broker.get_positions_dict()
        current_prices = self.broker.get_current_prices()

        auto_buy_profit_pct = self.config.get('auto_buy_profit_pct', 0.50)
        auto_buy_premium_threshold = self.config.get('auto_buy_premium_threshold', 20)

        for symbol, position in positions.items():
            # Only check positions of the specified type
            if not symbol.endswith(f"_{option_type}"):
                continue

            if position['quantity'] >= 0:  # Not a short position
                continue

            current_price = current_prices.get(symbol)
            if current_price is None:
                continue

            entry_price = position['avg_price']

            # Calculate profit percentage
            profit = entry_price - current_price
            profit_pct = profit / entry_price if entry_price > 0 else 0

            # Check if position meets auto-buy criteria
            should_close = False
            reason = ""

            if current_price <= auto_buy_premium_threshold:
                should_close = True
                reason = f"Auto-buy: premium Rs.{current_price:.2f} <= Rs.{auto_buy_premium_threshold}"
            elif profit_pct >= auto_buy_profit_pct:
                should_close = True
                reason = f"Auto-buy: profit {profit_pct:.1%} >= {auto_buy_profit_pct:.1%}"

            if should_close:
                print(f"{timestamp}: {reason} - {symbol}")
                self.broker.place_order(
                    symbol=symbol,
                    quantity=-position['quantity'],  # Close the position
                    timestamp=timestamp,
                    reason=reason
                )
