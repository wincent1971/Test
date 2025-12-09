"""
Data helpers for fetching and transforming OHLCV candles.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable

import pandas as pd

from .exchanges import ExchangeClient


COLUMNS = ("timestamp", "open", "high", "low", "close", "volume")


def ohlcv_to_dataframe(ohlcv: Iterable[Iterable[float]]) -> pd.DataFrame:
    """
    Convert raw ccxt-format OHLCV list into a pandas DataFrame.
    """

    df = pd.DataFrame(list(ohlcv), columns=COLUMNS)
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    return df


@dataclass(slots=True)
class MarketDataService:
    """
    Convenience wrapper to fetch time-series data.
    """

    exchange: ExchangeClient

    def recent_candles(self, symbol: str, timeframe: str, limit: int) -> pd.DataFrame:
        data = self.exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
        if not data:
            raise ValueError(f"No OHLC data returned for {symbol}")
        return ohlcv_to_dataframe(data)

    def latest_mid_price(self, symbol: str) -> float:
        tick = self.exchange.fetch_ticker(symbol)
        price = tick.get("last") or tick.get("close")
        if price is None:
            raise ValueError(f"No last price found in ticker payload: {tick}")
        return float(price)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)
