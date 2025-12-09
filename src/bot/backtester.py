"""
Simple event-driven backtester for the scalping strategy.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging

import pandas as pd

from .portfolio import Portfolio
from .strategies import ScalpingStrategy

LOGGER = logging.getLogger(__name__)


@dataclass
class BacktestResult:
    symbol: str
    trades: int
    ending_equity: float
    pnl: float
    max_drawdown: float


class Backtester:
    def __init__(self, initial_equity: float, base_currency: str = "USDT", fees_bps: float = 5.0) -> None:
        self.initial_equity = initial_equity
        self.base_currency = base_currency
        self.fees_bps = fees_bps

    def run(self, symbol: str, candles: pd.DataFrame, strategy: ScalpingStrategy) -> BacktestResult:
        portfolio = Portfolio(base_currency=self.base_currency, cash=self.initial_equity)
        equity_curve: list[float] = [self.initial_equity]
        trades = 0

        for idx in range(len(candles)):
            window = candles.iloc[: idx + 1].copy()
            now = window.iloc[-1]["timestamp"].to_pydatetime()
            price = float(window.iloc[-1]["close"])
            price_map = {symbol: price}

            signal = strategy.generate_signal(window, now)
            if signal.action == "hold":
                equity_curve.append(portfolio.equity(price_map))
                continue

            target_notional = portfolio.equity(price_map) * signal.size_fraction
            if target_notional <= 0:
                equity_curve.append(portfolio.equity(price_map))
                continue

            amount = target_notional / price
            fee = target_notional * (self.fees_bps / 10_000)

            if signal.action == "buy":
                portfolio.register_fill(symbol, "buy", price, amount, fee)
            else:
                current_size = portfolio.position_size(symbol)
                if current_size <= 0:
                    equity_curve.append(portfolio.equity(price_map))
                    continue
                portfolio.register_fill(symbol, "sell", price, min(amount, current_size), fee)

            trades += 1
            equity_curve.append(portfolio.equity(price_map))

        ending_equity = equity_curve[-1]
        pnl = ending_equity - self.initial_equity
        max_drawdown = _max_drawdown(equity_curve)
        LOGGER.info(
            "Backtest %s completed | ending equity=%.2f pnl=%.2f max_dd=%.2f%% trades=%s",
            symbol,
            ending_equity,
            pnl,
            max_drawdown * 100,
            trades,
        )
        return BacktestResult(
            symbol=symbol,
            trades=trades,
            ending_equity=ending_equity,
            pnl=pnl,
            max_drawdown=max_drawdown,
        )


def _max_drawdown(curve: list[float]) -> float:
    peak = curve[0]
    max_dd = 0.0
    for value in curve:
        if value > peak:
            peak = value
        drawdown = (peak - value) / peak if peak else 0.0
        if drawdown > max_dd:
            max_dd = drawdown
    return max_dd
