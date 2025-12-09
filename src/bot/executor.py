"""
Order sizing and execution utilities.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging

from .exchanges import ExchangeClient
from .portfolio import Portfolio
from .strategies import TradeSignal

LOGGER = logging.getLogger(__name__)


@dataclass
class TradeExecutor:
    exchange: ExchangeClient
    portfolio: Portfolio
    min_notional: float = 5.0

    def _calculate_order_size(self, symbol: str, signal: TradeSignal, price: float) -> float:
        equity = self.portfolio.equity({symbol: price})
        target_notional = equity * signal.size_fraction
        amount = target_notional / price
        return max(0.0, round(amount, 6))

    def execute(self, symbol: str, signal: TradeSignal, price: float) -> dict | None:
        if signal.action == "hold" or signal.size_fraction <= 0:
            return None

        side = "buy" if signal.action == "buy" else "sell"
        amount = self._calculate_order_size(symbol, signal, price)
        notional = amount * price
        if notional < self.min_notional:
            LOGGER.debug("Skipping %s - notional %.2f below min %.2f", symbol, notional, self.min_notional)
            return None

        order = self.exchange.create_order(symbol, side, "market", amount, price)
        self.portfolio.register_fill(symbol, side, price, amount)
        LOGGER.info("%s %s %.6f @ %.2f | reason=%s", side.upper(), symbol, amount, price, signal.reason)
        return order
