"""
Lightweight technical indicator utilities for scalping strategies.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def sma(series: pd.Series, window: int) -> pd.Series:
    """
    Simple moving average.
    """

    return series.rolling(window=window, min_periods=window).mean()


def ema(series: pd.Series, span: int) -> pd.Series:
    """
    Exponential moving average.
    """

    return series.ewm(span=span, adjust=False, min_periods=span).mean()


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """
    Relative Strength Index based on Wilder's smoothing.
    """

    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1 / period, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    output = 100 - (100 / (1 + rs))

    # Handle edge cases where there are only gains or losses.
    only_gains = (avg_gain > 0) & (avg_loss == 0)
    only_losses = (avg_loss > 0) & (avg_gain == 0)
    flat = (avg_gain == 0) & (avg_loss == 0)

    output = output.mask(only_gains, 100.0)
    output = output.mask(only_losses, 0.0)
    output = output.mask(flat, 50.0)
    return output


def vwap(df: pd.DataFrame) -> pd.Series:
    """
    Volume-Weighted Average Price for OHLCV dataframes.
    """

    pv = df["close"] * df["volume"]
    cumulative_pv = pv.cumsum()
    cumulative_volume = df["volume"].cumsum().replace(0, np.nan)
    return cumulative_pv / cumulative_volume
