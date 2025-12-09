"""
Entrypoint for running the scalping bot or performing backtests.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

from .backtester import Backtester
from .config import BotConfig, load_config, StrategyConfig
from .data import MarketDataService, now_utc
from .exchanges import CcxtExchangeClient, PaperExchangeClient
from .executor import TradeExecutor
from .portfolio import Portfolio
from .strategies import ScalpingStrategy

LOGGER = logging.getLogger("bot")


def build_strategies(strategy_cfgs: list[StrategyConfig]) -> dict[str, ScalpingStrategy]:
    return {cfg.symbol: ScalpingStrategy(cfg) for cfg in strategy_cfgs}


def run_backtests(cfg: BotConfig) -> None:
    exchange = CcxtExchangeClient(cfg.exchange)
    data_service = MarketDataService(exchange)
    backtester = Backtester(initial_equity=cfg.initial_equity, base_currency=cfg.base_currency)

    for strategy in build_strategies(cfg.strategies).values():
        candles = data_service.recent_candles(strategy.cfg.symbol, strategy.cfg.timeframe, cfg.data_lookback)
        result = backtester.run(strategy.cfg.symbol, candles, strategy)
        LOGGER.info(
            "%s backtest: pnl=%.2f equity=%.2f trades=%s max_dd=%.2f%%",
            strategy.cfg.symbol,
            result.pnl,
            result.ending_equity,
            result.trades,
            result.max_drawdown * 100,
        )


def run_trading_loop(cfg: BotConfig, max_iterations: int | None = None) -> None:
    data_exchange = CcxtExchangeClient(cfg.exchange)
    exec_exchange = data_exchange if cfg.mode == "live" else PaperExchangeClient()
    data_service = MarketDataService(data_exchange)
    portfolio = Portfolio(base_currency=cfg.base_currency, cash=cfg.initial_equity)
    executor = TradeExecutor(exec_exchange, portfolio)
    strategies = build_strategies(cfg.strategies)

    iterations = 0
    while True:
        for symbol, strategy in strategies.items():
            candles = data_service.recent_candles(symbol, strategy.cfg.timeframe, cfg.data_lookback)
            now = now_utc()
            price = float(candles.iloc[-1]["close"])
            signal = strategy.generate_signal(candles, now)

            if isinstance(exec_exchange, PaperExchangeClient):
                exec_exchange.update_price(symbol, price)

            executor.execute(symbol, signal, price)

        iterations += 1
        if max_iterations and iterations >= max_iterations:
            LOGGER.info("Reached max iterations (%s). Exiting loop.", max_iterations)
            break
        time.sleep(cfg.poll_interval)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="BTC/ETH scalping bot")
    parser.add_argument("--config", type=Path, help="Path to config YAML", default=None)
    parser.add_argument("--mode", choices=["paper", "live", "backtest"], help="Override run mode", default=None)
    parser.add_argument("--max-iterations", type=int, help="Max loop iterations (debugging)", default=None)
    parser.add_argument("--log-level", default="INFO")
    return parser.parse_args(argv)


def run_bot(argv: list[str] | None = None) -> None:
    args = parse_args(argv or sys.argv[1:])
    logging.basicConfig(level=getattr(logging, args.log_level.upper(), logging.INFO))

    cfg = load_config(args.config)
    if args.mode:
        cfg.mode = args.mode

    LOGGER.info("Starting bot in %s mode", cfg.mode)
    if cfg.mode == "backtest":
        run_backtests(cfg)
    else:
        run_trading_loop(cfg, max_iterations=args.max_iterations)


if __name__ == "__main__":
    run_bot()
