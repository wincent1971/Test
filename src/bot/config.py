"""
Configuration models and helpers for the scalping bot.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal
import os

import yaml


DEFAULT_SYMBOLS = ("BTC/USDT", "ETH/USDT")


@dataclass(slots=True)
class ExchangeConfig:
    """
    Parameters describing how to talk to an exchange.
    """

    name: str = "binance"
    sandbox: bool = True
    api_key: str | None = None
    secret: str | None = None
    password: str | None = None
    rate_limit_sleep: float = 0.5


@dataclass(slots=True)
class StrategyConfig:
    """
    Tunable knobs for a simple scalping strategy.
    """

    symbol: str = DEFAULT_SYMBOLS[0]
    timeframe: str = "1m"
    window: int = 42
    pullback_threshold: float = 0.0015  # 0.15%
    take_profit: float = 0.002  # 0.20%
    stop_loss: float = 0.001  # 0.10%
    rsi_upper: float = 68.0
    rsi_lower: float = 32.0
    max_position_fraction: float = 0.1  # 10% of equity
    cool_down_seconds: int = 60


@dataclass(slots=True)
class BotConfig:
    """
    Aggregate bot configuration.
    """

    mode: Literal["paper", "live", "backtest"] = "paper"
    poll_interval: float = 5.0
    base_currency: str = "USDT"
    initial_equity: float = 10_000.0
    data_lookback: int = 200
    backtest_days: int = 7
    exchange: ExchangeConfig = field(default_factory=ExchangeConfig)
    strategies: list[StrategyConfig] = field(
        default_factory=lambda: [StrategyConfig(symbol=symbol) for symbol in DEFAULT_SYMBOLS]
    )


def _load_yaml(path: Path) -> dict:
    """
    Load a YAML file if it exists, otherwise return an empty dict.
    """

    if not path.exists():
        return {}

    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def _apply_env_overrides(exchange_cfg: ExchangeConfig) -> None:
    """
    Fill sensitive exchange fields with environment variables if set.
    """

    exchange_cfg.api_key = os.getenv("BOT_API_KEY", exchange_cfg.api_key)
    exchange_cfg.secret = os.getenv("BOT_API_SECRET", exchange_cfg.secret)
    exchange_cfg.password = os.getenv("BOT_API_PASSWORD", exchange_cfg.password)


def bot_config_from_dict(data: dict) -> BotConfig:
    """
    Build a BotConfig from nested dictionaries with sane defaults.
    """

    exchange_data = data.get("exchange", {})
    exchange_cfg = ExchangeConfig(**exchange_data)

    strategies_data = data.get("strategies")
    strategies: list[StrategyConfig] = []
    if not strategies_data:
        strategies = [StrategyConfig(symbol=symbol) for symbol in DEFAULT_SYMBOLS]
    else:
        for entry in strategies_data:
            if "symbol" not in entry:
                raise ValueError("Each strategy config must include a symbol.")
            strategies.append(StrategyConfig(**entry))

    cfg = BotConfig(
        mode=data.get("mode", "paper"),
        poll_interval=data.get("poll_interval", 5.0),
        base_currency=data.get("base_currency", "USDT"),
        initial_equity=data.get("initial_equity", 10_000.0),
        data_lookback=data.get("data_lookback", 200),
        backtest_days=data.get("backtest_days", 7),
        exchange=exchange_cfg,
        strategies=strategies,
    )

    _apply_env_overrides(cfg.exchange)
    return cfg


def load_config(path: str | Path | None = None) -> BotConfig:
    """
    Load a config file if provided, otherwise return defaults.
    """

    if path is None:
        cfg = BotConfig()
        _apply_env_overrides(cfg.exchange)
        return cfg

    data = _load_yaml(Path(path))
    return bot_config_from_dict(data)
