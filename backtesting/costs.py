"""
Transaction cost and margin calculation for the Survivor strategy.

This module implements realistic Indian market costs:
- Brokerage
- STT (Securities Transaction Tax)
- Exchange fees
- GST
- Slippage
- SPAN + Exposure margin calculations
"""

from typing import Dict, Tuple
from dataclasses import dataclass


@dataclass
class TradeCost:
    """Breakdown of costs for a single trade"""
    brokerage: float
    stt: float
    exchange_fee: float
    gst: float
    slippage: float
    total: float


class CostCalculator:
    """Calculates realistic transaction costs for Indian options trading"""

    # NIFTY lot size
    LOT_SIZE = 50

    def __init__(self, config: Dict):
        self.config = config

        # Brokerage
        self.brokerage_per_order = config.get('brokerage_per_order', 20.0)  # ₹20 flat per order
        self.brokerage_pct = config.get('brokerage_pct', 0.0)  # Alternative: percentage-based

        # STT (Securities Transaction Tax)
        # For options: 0.0625% on sell side (premium value)
        # Reduced to 0.05% as per spec
        self.stt_rate = config.get('stt_rate', 0.0005)  # 0.05%

        # Exchange fees (NSE)
        self.exchange_fee_per_lot = config.get('exchange_fee_per_lot', 0.05)  # ₹0.05 per lot

        # SEBI turnover fee
        self.sebi_fee_rate = config.get('sebi_fee_rate', 0.0001)  # 0.01% of turnover

        # GST on brokerage + exchange fees
        self.gst_rate = config.get('gst_rate', 0.18)  # 18%

        # Slippage
        self.slippage_bps = config.get('slippage_bps', 5)  # 5 bps default
        self.slippage_ticks = config.get('slippage_ticks', 0)  # Alternative: fixed ticks

    def calculate_trade_cost(
        self,
        premium: float,
        quantity: int,
        is_buy: bool = False
    ) -> TradeCost:
        """
        Calculate total cost for a single option trade.

        Args:
            premium: Option premium per unit (₹)
            quantity: Number of lots
            is_buy: True if buying, False if selling

        Returns:
            TradeCost object with breakdown
        """
        # Contract value
        contract_value = premium * abs(quantity) * self.LOT_SIZE

        # 1. Brokerage
        if self.brokerage_pct > 0:
            brokerage = contract_value * self.brokerage_pct
        else:
            brokerage = self.brokerage_per_order

        # 2. STT (only on sell side for options)
        if not is_buy:
            stt = contract_value * self.stt_rate
        else:
            stt = 0.0

        # 3. Exchange fees
        exchange_fee = self.exchange_fee_per_lot * abs(quantity)

        # 4. SEBI turnover fee
        sebi_fee = contract_value * self.sebi_fee_rate

        # 5. GST (on brokerage + exchange fees)
        taxable_amount = brokerage + exchange_fee + sebi_fee
        gst = taxable_amount * self.gst_rate

        # 6. Slippage
        if self.slippage_ticks > 0:
            slippage = self.slippage_ticks * abs(quantity) * self.LOT_SIZE
        else:
            slippage = contract_value * (self.slippage_bps / 10000)

        # Total cost
        total = brokerage + stt + exchange_fee + sebi_fee + gst + slippage

        return TradeCost(
            brokerage=brokerage,
            stt=stt,
            exchange_fee=exchange_fee + sebi_fee,
            gst=gst,
            slippage=slippage,
            total=total
        )

    def get_execution_price_with_slippage(
        self,
        market_price: float,
        is_buy: bool
    ) -> float:
        """
        Calculate execution price including slippage.

        Args:
            market_price: Current market price
            is_buy: True if buying, False if selling

        Returns:
            Execution price after slippage
        """
        if self.slippage_ticks > 0:
            # Fixed tick slippage
            tick_size = 0.05  # NIFTY options tick size
            slippage_amount = self.slippage_ticks * tick_size
        else:
            # Percentage slippage
            slippage_amount = market_price * (self.slippage_bps / 10000)

        # Buy at higher price, sell at lower price
        if is_buy:
            return market_price + slippage_amount
        else:
            return market_price - slippage_amount


class MarginCalculator:
    """
    Calculates SPAN + Exposure margin for NIFTY options.

    This is a simplified model. Real SPAN margin is complex and
    depends on volatility, time to expiry, and portfolio composition.
    """

    LOT_SIZE = 50

    def __init__(self, config: Dict):
        self.config = config

        # Simplified margin parameters
        # Real margin varies by volatility and time to expiry
        self.span_pct_of_notional = config.get('span_pct_of_notional', 0.12)  # ~12% of notional
        self.exposure_pct_of_notional = config.get('exposure_pct_of_notional', 0.03)  # ~3% additional

        # Margin benefit for spreads (not fully implemented yet)
        self.spread_benefit_pct = config.get('spread_benefit_pct', 0.30)  # 30% benefit for spreads

    def calculate_span_margin(
        self,
        spot_price: float,
        strike: int,
        option_type: str,
        premium: float,
        quantity: int
    ) -> float:
        """
        Calculate SPAN margin for a short option position.

        Simplified formula:
        SPAN ≈ max(
            12% of notional - OTM amount,
            premium
        )

        Args:
            spot_price: Current NIFTY spot price
            strike: Option strike price
            option_type: 'CE' or 'PE'
            premium: Option premium
            quantity: Number of lots (negative for short)

        Returns:
            SPAN margin required
        """
        if quantity >= 0:  # No margin for long positions (just premium paid)
            return 0.0

        notional = spot_price * abs(quantity) * self.LOT_SIZE

        # Calculate OTM amount
        if option_type == 'CE':
            otm_amount = max(0, strike - spot_price) * abs(quantity) * self.LOT_SIZE
        else:  # PE
            otm_amount = max(0, spot_price - strike) * abs(quantity) * self.LOT_SIZE

        # SPAN margin
        span = max(
            notional * self.span_pct_of_notional - otm_amount,
            premium * abs(quantity) * self.LOT_SIZE
        )

        return span

    def calculate_exposure_margin(
        self,
        spot_price: float,
        quantity: int
    ) -> float:
        """
        Calculate exposure margin (additional buffer).

        Args:
            spot_price: Current NIFTY spot price
            quantity: Number of lots (negative for short)

        Returns:
            Exposure margin required
        """
        if quantity >= 0:
            return 0.0

        notional = spot_price * abs(quantity) * self.LOT_SIZE
        return notional * self.exposure_pct_of_notional

    def calculate_total_margin(
        self,
        spot_price: float,
        strike: int,
        option_type: str,
        premium: float,
        quantity: int
    ) -> Tuple[float, float, float]:
        """
        Calculate total margin requirement.

        Returns:
            (span_margin, exposure_margin, total_margin) tuple
        """
        span = self.calculate_span_margin(spot_price, strike, option_type, premium, quantity)
        exposure = self.calculate_exposure_margin(spot_price, quantity)
        total = span + exposure

        return span, exposure, total

    def calculate_portfolio_margin(
        self,
        spot_price: float,
        positions: Dict
    ) -> Dict[str, float]:
        """
        Calculate total margin for entire portfolio.

        This is simplified - real portfolio margin has offsets for spreads.

        Args:
            spot_price: Current NIFTY spot price
            positions: Dict of positions

        Returns:
            Dict with margin breakdown
        """
        total_span = 0.0
        total_exposure = 0.0

        for symbol, position in positions.items():
            if position['quantity'] >= 0:
                continue

            # Parse symbol to get strike and type
            # Format: NIFTY_YYYYMMDD_STRIKE_CE/PE
            parts = symbol.split('_')
            if len(parts) != 4:
                continue

            strike = int(parts[2])
            option_type = parts[3]
            premium = position['avg_price']
            quantity = position['quantity']

            span, exposure, _ = self.calculate_total_margin(
                spot_price, strike, option_type, premium, quantity
            )

            total_span += span
            total_exposure += exposure

        return {
            'span_margin': total_span,
            'exposure_margin': total_exposure,
            'total_margin': total_span + total_exposure
        }
