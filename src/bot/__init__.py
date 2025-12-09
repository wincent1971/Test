"""
Scalping bot package exposing builder helpers.
"""

from __future__ import annotations

from typing import Sequence

from .config import BotConfig, ExchangeConfig, StrategyConfig


def run_bot(argv: Sequence[str] | None = None) -> None:
    from .main import run_bot as _run_bot

    _run_bot(argv)


__all__ = [
    "BotConfig",
    "ExchangeConfig",
    "StrategyConfig",
    "run_bot",
]
