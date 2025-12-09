import pandas as pd
from datetime import datetime, timezone, timedelta

from bot.config import StrategyConfig
from bot.strategies import ScalpingStrategy


def _make_candles(prices: list[float]) -> pd.DataFrame:
    base = datetime(2024, 1, 1, tzinfo=timezone.utc)
    rows = []
    for idx, price in enumerate(prices):
        ts = base + timedelta(minutes=idx)
        rows.append(
            {
                "timestamp": ts,
                "open": price,
                "high": price * 1.005,
                "low": price * 0.995,
                "close": price,
                "volume": 10 + idx,
            }
        )
    return pd.DataFrame(rows)


def test_strategy_requires_history():
    cfg = StrategyConfig(window=10, symbol="BTC/USDT")
    strategy = ScalpingStrategy(cfg)
    candles = _make_candles([100] * 5)

    signal = strategy.generate_signal(candles, datetime.now(timezone.utc))
    assert signal.action == "hold"
    assert signal.reason == "Insufficient history"


def test_strategy_exits_on_take_profit():
    cfg = StrategyConfig(window=5, symbol="BTC/USDT", take_profit=0.001, stop_loss=0.01, rsi_upper=60, rsi_lower=40)
    strategy = ScalpingStrategy(cfg)
    prices = [100 + 0.5 * i for i in range(25)]
    candles = _make_candles(prices)

    # Pretend we're already long from 100
    strategy.state.size = 0.1
    strategy.state.entry_price = 100.0

    signal = strategy.generate_signal(candles, datetime.now(timezone.utc))
    assert signal.action == "sell"
    assert "Take profit" in signal.reason
