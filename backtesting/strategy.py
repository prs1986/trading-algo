from collections import defaultdict
from datetime import time

class SurvivorStrategy:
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
        self.strangle_initiated_for_week = False

    def on_bar(self, timestamp, spot_price):
        """
        Main strategy logic executed on each bar of NIFTY 50 spot data.
        """
        # 1. Time Filters
        current_time = timestamp.time()
        if current_time < time(9, 15) or current_time > time(15, 15):
            return

        # End of week exit
        expiry_date = self.utils.get_weekly_expiry(timestamp.date())
        if timestamp.date() == expiry_date and current_time >= time(15, 10):
            self.broker.close_all_positions(timestamp)
            return

        # 2. Initiate Base Strangle for the week
        if not self.strangle_initiated_for_week:
            # Logic to check if it's the start of a new weekly cycle
            # This is a simplified check. A more robust check would be needed.
            if timestamp.weekday() == self.config.get('strangle_init_day', 3): # Thursday
                self._initiate_base_strangle(timestamp, spot_price)
                self.strangle_initiated_for_week = True

        # Reset flag for next week
        if timestamp.weekday() > self.config.get('strangle_init_day', 3):
            self.strangle_initiated_for_week = False

        # 3. Survivor Adjustment Logic
        # Uptrend Logic
        if spot_price > self.nifty_pe_last_value and (spot_price - self.nifty_pe_last_value) >= self.config['pe_gap']:
            self._handle_pe_sell(timestamp, spot_price)
            self.last_pe_trigger_high = max(self.last_pe_trigger_high, spot_price)

        # Downtrend Logic
        if spot_price < self.nifty_ce_last_value and (self.nifty_ce_last_value - spot_price) >= self.config['ce_gap']:
            self._handle_ce_sell(timestamp, spot_price)
            self.last_ce_trigger_low = min(self.last_ce_trigger_low, spot_price)

        # 4. Reset Logic
        if self.pe_sold_flag and spot_price <= (self.last_pe_trigger_high - self.config['pe_reset_gap']):
            self.nifty_pe_last_value = spot_price + self.config.get('reset_buffer', 10)

        if self.ce_sold_flag and spot_price >= (self.last_ce_trigger_low + self.config['ce_reset_gap']):
            self.nifty_ce_last_value = spot_price - self.config.get('reset_buffer', 10)

    def _initiate_base_strangle(self, timestamp, spot_price):
        print(f"{timestamp}: Initiating base strangle at spot {spot_price}")
        expiry = self.utils.get_weekly_expiry(timestamp.date())

        # Sell CE
        ce_strike = self.utils.round_to_valid_strike(spot_price + 300)
        self.broker.place_order(
            symbol=f"NIFTY_{expiry.strftime('%Y%m%d')}_{ce_strike}_CE",
            quantity=-self.config['base_strangle_qty'],
            timestamp=timestamp
        )

        # Sell PE
        pe_strike = self.utils.round_to_valid_strike(spot_price - 300)
        self.broker.place_order(
            symbol=f"NIFTY_{expiry.strftime('%Y%m%d')}_{pe_strike}_PE",
            quantity=-self.config['base_strangle_qty'],
            timestamp=timestamp
        )

        # Initialize Survivor boundaries
        self.nifty_pe_last_value = self.config['pe_start']
        self.nifty_ce_last_value = self.config['ce_start']

    def _handle_pe_sell(self, timestamp, spot_price):
        expiry = self.utils.get_weekly_expiry(timestamp.date())
        strike = self.utils.round_to_valid_strike(spot_price - self.config['pe_symbol_gap'])

        # In a real implementation, you would check the premium here
        # using the data_handler before placing the order.

        self.broker.place_order(
            symbol=f"NIFTY_{expiry.strftime('%Y%m%d')}_{strike}_PE",
            quantity=-self.config['pe_qty'],
            timestamp=timestamp
        )
        self.nifty_pe_last_value = spot_price
        self.pe_sold_flag = True

    def _handle_ce_sell(self, timestamp, spot_price):
        expiry = self.utils.get_weekly_expiry(timestamp.date())
        strike = self.utils.round_to_valid_strike(spot_price + self.config['ce_symbol_gap'])

        self.broker.place_order(
            symbol=f"NIFTY_{expiry.strftime('%Y%m%d')}_{strike}_CE",
            quantity=-self.config['ce_qty'],
            timestamp=timestamp
        )
        self.nifty_ce_last_value = spot_price
        self.ce_sold_flag = True
