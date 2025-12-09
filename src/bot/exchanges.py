"""
Exchange client abstractions used by the scalping bot.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Protocol, Any
import logging
import time

import ccxt  # type: ignore

from .config import ExchangeConfig

LOGGER = logging.getLogger(__name__)


class ExchangeClient(Protocol):
    """
    Minimal surface area required by the strategies.
    """

    def fetch_ohlcv(self, symbol: str, timeframe: str, limit: int) -> list[list[float]]:
        ...

    def fetch_ticker(self, symbol: str) -> dict[str, Any]:
        ...

    def create_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        amount: float,
        price: float | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        ...


def _build_ccxt_client(cfg: ExchangeConfig) -> ccxt.Exchange:
    """
    Instantiate and return a configured ccxt exchange client.
    """

    exchange_class = getattr(ccxt, cfg.name)
    client: ccxt.Exchange = exchange_class(
        {
            "enableRateLimit": True,
            "rateLimit": 200,
            "options": {"defaultType": "future"},
        }
    )

    if cfg.api_key and cfg.secret:
        client.apiKey = cfg.api_key
        client.secret = cfg.secret
        if cfg.password:
            client.password = cfg.password

    if hasattr(client, "set_sandbox_mode"):
        client.set_sandbox_mode(cfg.sandbox)

    return client


@dataclass
class CcxtExchangeClient:
    """
    Thin wrapper around ccxt to match the ExchangeClient protocol.
    """

    cfg: ExchangeConfig
    client: ccxt.Exchange = field(init=False)

    def __post_init__(self) -> None:
        self.client = _build_ccxt_client(self.cfg)

    def fetch_ohlcv(self, symbol: str, timeframe: str, limit: int) -> list[list[float]]:
        return self.client.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)

    def fetch_ticker(self, symbol: str) -> dict[str, Any]:
        return self.client.fetch_ticker(symbol)

    def create_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        amount: float,
        price: float | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        params = params or {}
        LOGGER.info("Placing %s %s order for %s (qty=%s)", side, order_type, symbol, amount)
        attempts = 0
        while True:
            try:
                return self.client.create_order(symbol, order_type, side, amount, price, params)
            except ccxt.RateLimitExceeded as exc:
                attempts += 1
                LOGGER.warning("Rate limit hit (%s). Sleeping %.2fs", exc, self.cfg.rate_limit_sleep)
                time.sleep(self.cfg.rate_limit_sleep)
                if attempts >= 5:
                    raise


@dataclass
class PaperFill:
    """
    Lightweight representation of a paper trade execution.
    """

    symbol: str
    side: str
    amount: float
    price: float
    timestamp: datetime


@dataclass
class PaperExchangeClient:
    """
    Simplified exchange used for backtesting/paper trading.
    """

    prices: dict[str, float] = field(default_factory=dict)
    fills: list[PaperFill] = field(default_factory=list)

    def update_price(self, symbol: str, price: float) -> None:
        self.prices[symbol] = price

    def fetch_ohlcv(self, symbol: str, timeframe: str, limit: int) -> list[list[float]]:
        raise NotImplementedError("PaperExchangeClient cannot fetch OHLCV snapshots directly.")

    def fetch_ticker(self, symbol: str) -> dict[str, Any]:
        price = self.prices.get(symbol)
        if price is None:
            raise ValueError(f"No price cached for {symbol}")
        return {"symbol": symbol, "last": price}

    def create_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        amount: float,
        price: float | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        del order_type, params
        price = price or self.prices.get(symbol)
        if price is None:
            raise ValueError(f"No price available for {symbol}")

        fill = PaperFill(symbol=symbol, side=side, amount=amount, price=price, timestamp=datetime.now(timezone.utc))
        self.fills.append(fill)
        LOGGER.info("[PAPER] %s %s @ %.2f (%s)", side.upper(), symbol, price, amount)
        return {
            "id": f"paper-{len(self.fills)}",
            "symbol": symbol,
            "side": side,
            "price": price,
            "amount": amount,
            "status": "closed",
            "timestamp": fill.timestamp.timestamp(),
        }
