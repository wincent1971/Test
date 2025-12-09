"""
Portfolio and risk management helpers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict
import logging

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class Position:
    symbol: str
    size: float = 0.0
    entry_price: float = 0.0

    def market_value(self, price: float) -> float:
        return self.size * price


@dataclass
class Portfolio:
    base_currency: str
    cash: float
    positions: Dict[str, Position] = field(default_factory=dict)

    def equity(self, price_map: dict[str, float]) -> float:
        total = self.cash
        for symbol, position in self.positions.items():
            price = price_map.get(symbol)
            if price:
                total += position.market_value(price)
        return total

    def position_size(self, symbol: str) -> float:
        return self.positions.get(symbol, Position(symbol)).size

    def update_position(self, symbol: str, size_delta: float, fill_price: float) -> None:
        position = self.positions.get(symbol)
        if not position:
            position = Position(symbol=symbol)
            self.positions[symbol] = position

        new_size = position.size + size_delta
        if abs(new_size) < 1e-6:
            LOGGER.debug("Closing %s position", symbol)
            position.size = 0.0
            position.entry_price = 0.0
            return

        position.entry_price = fill_price
        position.size = new_size

    def register_fill(self, symbol: str, side: str, price: float, amount: float, fee: float = 0.0) -> None:
        cost = price * amount
        if side == "buy":
            self.cash -= cost + fee
            self.update_position(symbol, amount, price)
        else:
            self.cash += cost - fee
            self.update_position(symbol, -amount, price)

    def available_capital(self) -> float:
        return self.cash
