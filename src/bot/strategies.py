"""
Trading strategies and signal generation for scalping BTC/ETH.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Literal
import logging

import pandas as pd

from .config import StrategyConfig
from .indicators import ema, rsi, vwap

LOGGER = logging.getLogger(__name__)

Action = Literal["buy", "sell", "hold"]


@dataclass(slots=True)
class TradeSignal:
    """
    Structured response returned by a strategy.
    """

    action: Action
    size_fraction: float = 0.0
    stop_loss: float | None = None
    take_profit: float | None = None
    reason: str = ""


@dataclass(slots=True)
class PositionState:
    """
    Lightweight position tracking to avoid over-trading.
    """

    size: float = 0.0
    entry_price: float | None = None
    last_trade_at: datetime | None = None


@dataclass(slots=True)
class ScalpingStrategy:
    """
    Combines VWAP pullback and RSI fade logic in a single class.
    """

    cfg: StrategyConfig
    state: PositionState = field(default_factory=PositionState)

    def _cooldown_active(self, now: datetime) -> bool:
        if not self.state.last_trade_at:
            return False
        return now - self.state.last_trade_at < timedelta(seconds=self.cfg.cool_down_seconds)

    def _enrich_indicators(self, candles: pd.DataFrame) -> pd.DataFrame:
        df = candles.copy()
        df["ema_fast"] = ema(df["close"], span=max(5, self.cfg.window // 4))
        df["ema_slow"] = ema(df["close"], span=self.cfg.window)
        df["vwap"] = vwap(df)
        df["rsi"] = rsi(df["close"])
        return df.dropna().copy()

    def _should_enter_long(self, row: pd.Series) -> tuple[bool, str]:
        below_vwap = (row["vwap"] - row["close"]) / row["vwap"] >= self.cfg.pullback_threshold
        bullish_alignment = row["ema_fast"] > row["ema_slow"]
        oversold = row["rsi"] <= self.cfg.rsi_lower
        if below_vwap and bullish_alignment and oversold:
            return True, "VWAP pullback + RSI oversold"
        return False, ""

    def _should_exit_long(self, row: pd.Series) -> tuple[bool, str]:
        if self.state.entry_price is None:
            return False, ""
        pnl = (row["close"] - self.state.entry_price) / self.state.entry_price
        stop_hit = pnl <= -self.cfg.stop_loss
        target_hit = pnl >= self.cfg.take_profit
        momentum_rollover = row["rsi"] >= self.cfg.rsi_upper
        if stop_hit:
            return True, "Stop loss triggered"
        if target_hit:
            return True, "Take profit reached"
        if momentum_rollover:
            return True, "RSI overbought exit"
        return False, ""

    def generate_signal(self, candles: pd.DataFrame, now: datetime) -> TradeSignal:
        if len(candles) < self.cfg.window:
            return TradeSignal(action="hold", reason="Insufficient history")

        enriched = self._enrich_indicators(candles)
        if enriched.empty:
            return TradeSignal(action="hold", reason="Indicators unavailable")

        latest = enriched.iloc[-1]

        if self.state.size > 0:
            exit_long, reason = self._should_exit_long(latest)
            if exit_long:
                LOGGER.debug("%s exit signal: %s", self.cfg.symbol, reason)
                self.state.size = 0.0
                self.state.entry_price = None
                self.state.last_trade_at = now
                return TradeSignal(action="sell", size_fraction=1.0, reason=reason)

        if self._cooldown_active(now):
            return TradeSignal(action="hold", reason="Cooldown active")

        enter_long, reason = self._should_enter_long(latest)
        if enter_long:
            LOGGER.debug("%s entry signal: %s", self.cfg.symbol, reason)
            self.state.size = self.cfg.max_position_fraction
            self.state.entry_price = float(latest["close"])
            self.state.last_trade_at = now
            return TradeSignal(
                action="buy",
                size_fraction=self.cfg.max_position_fraction,
                stop_loss=self.state.entry_price * (1 - self.cfg.stop_loss),
                take_profit=self.state.entry_price * (1 + self.cfg.take_profit),
                reason=reason,
            )

        return TradeSignal(action="hold", reason="No edge detected")
