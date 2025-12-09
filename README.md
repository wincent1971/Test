# BTC/ETH Scalping Bot

Automated trading bot that implements short-term scalping strategies for BTC and ETH using VWAP pullbacks and RSI fades. The bot can run in three modes:

- `backtest` – Fetch historical candles from the configured exchange and simulate strategy performance.
- `paper` – Stream live data but execute trades on an internal paper ledger so you can validate behaviour without risking capital.
- `live` – Stream live data and send market orders through the configured exchange (requires valid API credentials).

## Project Structure

- `src/bot/config.py` – Dataclasses and helpers for loading bot/exchange/strategy configuration.
- `src/bot/indicators.py` – VWAP, EMA, SMA, RSI utilities.
- `src/bot/strategies.py` – VWAP pullback + RSI fade logic plus signal state tracking.
- `src/bot/exchanges.py` – Exchange client abstractions (ccxt + paper simulator).
- `src/bot/data.py` – OHLCV transformation utilities and market data service.
- `src/bot/portfolio.py` – Cash/position tracking and mark-to-market logic.
- `src/bot/executor.py` – Order sizing and routing to the exchange client.
- `src/bot/backtester.py` – Lightweight event-driven backtester.
- `src/bot/main.py` – CLI entrypoint for running the bot or backtests.

## Quick Start

1. **Install dependencies (editable mode so `bot` is importable)**

   ```bash
   pip install -e .
   ```

2. **Create a config**

   ```bash
   cp config.sample.yaml config.yaml
   # Edit config.yaml to tweak strategy parameters or exchange info
   ```

3. **Provide credentials (live/paper)**

   Export your keys so sensitive info stays out of config files:

   ```bash
   export BOT_API_KEY=xxxx
   export BOT_API_SECRET=yyyy
   export BOT_API_PASSWORD=optional
   ```

4. **Run a quick backtest**

   ```bash
   python -m bot.main --mode backtest --config config.yaml --log-level INFO
   ```

5. **Paper trade for a handful of iterations**

   ```bash
   python -m bot.main --mode paper --config config.yaml --max-iterations 5
   ```

   Remove `--max-iterations` to let it run indefinitely. Switch `--mode live` only after you are confident and have sandboxed first.

6. **Run the sanity tests**

   ```bash
   python -m pytest
   ```

## Strategy Overview

For each configured symbol (defaults: BTC/USDT & ETH/USDT):

1. Fetch a rolling window of 1 minute candles.
2. Derive EMA (fast/slow), VWAP, and RSI readings.
3. **Entry**: go long when price dips below VWAP by the configured threshold while RSI is oversold and fast EMA is above slow EMA.
4. **Exit**: close when take-profit or stop-loss is hit, or if RSI flags overbought momentum.
5. Per-trade cooldowns prevent over-trading noisy chop.

Risk is managed via `max_position_fraction` (fraction of portfolio equity committed per trade) plus hard take-profit/stop-loss levels defined in config.

## Notes & Next Steps

- The bot currently uses ccxt for both historical data and live polling. You can switch the exchange in `config.yaml` to any ccxt-supported venue that offers BTC/ETH perpetuals or spot pairs.
- Consider enriching `Portfolio` with leverage handling or hedged short logic if you need bi-directional scalping.
- Add persistence (SQLite/Timescale) to store fills and metrics across sessions.
- For production deployments, wrap the loop in a process supervisor and add alerting/health checks.
