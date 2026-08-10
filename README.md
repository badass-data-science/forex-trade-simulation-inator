# forex-trade-simulation-inator

A cost-aware trade backtest simulator, deliberately isolated from any
particular model, training pipeline, or data source.

## Status

Extracted from a sibling project (`forex-strategy`, part of a longer-running
forex pair-screening investigation) — `trade_simulator/backtest.py` and
`trade_simulator/portfolio.py` are the real, in-use simulator code, not a
placeholder.

## Installation

```
uv sync --all-extras   # or: pip install -e ".[dev]"
```

Requires Python >= 3.11. No credentials, network access, or external
services needed to install, run, or test.

## Usage

```python
from trade_simulator.backtest import simulate_trades

result = simulate_trades(
    positions,             # +1/0/-1 per row -- decided by YOUR model/strategy
    long_raw_return_pct, short_raw_return_pct,  # each side's own outcome
    spread, price,
)
print(result.net_pnl_pct, result.win_rate)
```

See `trade_simulator/backtest.py`'s docstrings for the full argument set
(swap/rollover cost, position sizing, flatten-before-rollover), and
`trade_simulator/portfolio.py` for combining several instruments' results
into portfolio-level Sharpe/drawdown/correlation stats.

## Design intent

The simulator's contract is deliberately narrow: given **positions** (a
directional call already made — long/flat/short, or a sized equivalent)
alongside that instrument's own returns, spread, and price for the same
rows, it computes realized P&L net of trading costs. It has no notion of
"model," "features," or where the data came from.

That narrow contract is the point. It means the simulator can sit behind
*any* upstream decision process — a classifier's argmax, a regression
threshold, an ensemble vote, a rule-based system, a human's discretionary
calls — without needing to know or care which one produced the positions
it's handed. Translating a specific model's output into a `positions` array
is the calling code's job, not this repo's.

In scope:
- Single-instrument trade simulation (`trade_simulator/backtest.py`):
  entries/exits, spread cost, optional swap/rollover cost, position sizing —
  producing per-trade and aggregate P&L.
- Portfolio-level analysis (`trade_simulator/portfolio.py`) across multiple
  instruments: bucketing per-trade P&L into daily P&L, Sharpe ratio, max
  drawdown, and pairwise correlation between instruments' daily P&L (the
  diversification signature).

Deliberately **out of scope**, and expected to stay in whichever project
trains the model instead: prediction-to-position adapters tied to a
specific label scheme (e.g. a 3-class softmax convention), live data-source
lookups (swap rates, InfluxDB, broker APIs), and model-registry/experiment-
tracking glue (e.g. MLflow). Those are consumer-side concerns, not
simulator concerns.

## License

MIT — see `LICENSE`.
