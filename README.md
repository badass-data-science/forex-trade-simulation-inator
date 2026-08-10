# forex-trade-simulation-inator

[![CI](https://github.com/badass-data-science/forex-trade-simulation-inator/actions/workflows/ci.yml/badge.svg)](https://github.com/badass-data-science/forex-trade-simulation-inator/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python >= 3.11](https://img.shields.io/badge/python-%3E%3D3.11-blue.svg)](pyproject.toml)
[![Checked with mypy](https://img.shields.io/badge/mypy-strict-blue.svg)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

A cost-aware trade backtest simulator, deliberately isolated from any
particular model, training pipeline, or data source.

## Status

Extracted from a sibling project (`forex-strategy`, part of a longer-running
forex pair-screening investigation) — `src/trade_simulator/backtest.py` and
`src/trade_simulator/portfolio.py` are the real, in-use simulator code, not
a placeholder.

## Installation

```
pip install -e ".[dev]"
```

Requires Python >= 3.11. No credentials, network access, or external
services needed to install, run, or test.

## Development

```
pytest                        # run the test suite (36 tests)
ruff check .                  # lint
ruff format --check .         # formatting check (drop --check to auto-format)
mypy src/trade_simulator      # strict static type checking
```

All four run in CI (`.github/workflows/ci.yml`) on every push/PR, across
Python 3.11-3.13. `pyproject.toml` is the single source of truth for lint
(`[tool.ruff]`) and type-checking (`[tool.mypy]`, run in `strict` mode)
configuration.

Optionally, install [pre-commit](https://pre-commit.com/) hooks to run
`ruff check --fix`, `ruff format`, and `mypy` automatically before each
commit:

```
pre-commit install
```

## Usage

All arrays below are plain `numpy.ndarray` (or anything `numpy.asarray`
accepts, e.g. a `pandas.Series` or Python list) of length `n`, one entry per
row/bar. There is no project-specific type to import to construct arguments
— that's a deliberate design choice, see "Design intent" below.

### Simulating a single instrument: `simulate_trades`

```python
from trade_simulator.backtest import simulate_trades

result = simulate_trades(
    positions,
    long_raw_return_pct,
    short_raw_return_pct,
    spread,
    price,
    position_size=None,
    entry_timestamp=None,
    long_exit_timestamp=None,
    short_exit_timestamp=None,
    long_swap_cost_pct_per_night=0.0,
    short_swap_cost_pct_per_night=0.0,
    flatten_before_rollover=False,
)
```

#### Required, positional arguments

- **`positions`** — `np.ndarray` of length `n`, values `+1` (long) / `0`
  (flat) / `-1` (short), or a signed float equivalent. This is the
  already-decided directional call for each row — produced by *your*
  model, rule, or human judgement, upstream of this function. `simulate_trades`
  has no opinion about how it was produced; it only reads the sign
  (`> 0` → long, otherwise → short/flat).
- **`long_raw_return_pct`** — `np.ndarray[float]` of length `n`. The raw
  percentage return that a **long** position on this row would actually
  realize (e.g. `0.10` for +0.10%), regardless of whether `positions` says
  long or short on that row. This must be the long side's own true,
  observed outcome — not a value that's already been filtered by what was
  predicted.
- **`short_raw_return_pct`** — `np.ndarray[float]` of length `n`. Same idea
  as `long_raw_return_pct`, but the **short** side's own true outcome for
  that row. `simulate_trades` selects `long_raw_return_pct` for rows where
  `positions > 0` and `short_raw_return_pct` otherwise, so that a
  wrong-direction call is priced using the real outcome of the side
  actually taken. **Passing the same array for both arguments silently
  misprices every wrong-direction trade** — always pass each side's real,
  independent value.
- **`spread`** — `np.ndarray[float]` of length `n`. The raw (i.e.
  non-percentage, same units as `price`) bid-ask spread for that row.
  Charged as a full round-trip cost (one full spread-width), since entering
  at ask and exiting at bid (or the reverse, for a short) costs one
  spread-width relative to the mid-price the returns are measured from. The
  entry bar's spread stands in for both legs — no separate exit-bar spread
  is required as input.
- **`price`** — `np.ndarray[float]` of length `n`. The raw reference price
  for that row (same units as `spread`, e.g. `1.10` for a EUR/USD-style
  quote), used only to convert `spread` into a percentage cost
  (`spread / price`).

#### Optional, keyword-only arguments

- **`position_size`** — `np.ndarray[float]` of length `n`, default `None`
  (treated as all `1.0`, i.e. full size every row). A non-negative
  magnitude scaler: a `0.3`-size row produces 30% of a full-size row's
  gross P&L **and** 30% of its cost, not a discounted cost at full P&L.
  Must be `>= 0` — it scales magnitude only; direction still comes
  entirely from `positions`' own sign. Passing a negative value raises
  `ValueError`, since a negative size could silently flip which side
  (`long_raw_return_pct` vs `short_raw_return_pct`) gets used for pricing.
  See `position_size_from_realized_volatility` below for one way to
  generate this array from realized volatility.
- **`entry_timestamp`** — `np.ndarray[float]` of length `n`, default
  `None`. Unix timestamp (seconds since the epoch) marking when each row's
  position was entered. Required only if you use swap cost
  (`long_swap_cost_pct_per_night`/`short_swap_cost_pct_per_night` != 0) or
  `flatten_before_rollover=True`; otherwise leave it `None`.
- **`long_exit_timestamp`** — `np.ndarray[float]` of length `n`, default
  `None`. Unix timestamp for when a **long** position on this row would
  exit — i.e. the long side's own exit time, independent of what
  `positions` actually says for that row. Required under the same
  conditions as `entry_timestamp`.
- **`short_exit_timestamp`** — `np.ndarray[float]` of length `n`, default
  `None`. Same idea as `long_exit_timestamp`, but the **short** side's own
  exit time. `simulate_trades` selects whichever of
  `long_exit_timestamp`/`short_exit_timestamp` matches each row's own
  `positions` sign before counting rollovers crossed — same
  own-side-only rule as `long_raw_return_pct`/`short_raw_return_pct`.
- **`long_swap_cost_pct_per_night`** — `float`, default `0.0`. The
  percentage cost charged per 5pm America/New York rollover boundary
  actually crossed (via `count_rollovers_crossed`, DST-aware) while
  holding a **long** position, e.g. `0.05` for -0.05% per night held. Set
  to `0.0` (the default) to skip swap cost entirely.
- **`short_swap_cost_pct_per_night`** — `float`, default `0.0`. Same idea,
  but the rate charged for a **short** position. Long and short swap rates
  are genuinely independent, differently-signed real-world numbers (not
  one rate mirrored with a sign flip) — pass each side's real rate rather
  than reusing one value for both.
- **`flatten_before_rollover`** — `bool`, default `False`. When `True`,
  implements a "flatten by 5pm" rule instead of paying swap: any row whose
  holding period would cross a rollover boundary is forced flat (excluded
  from trades) rather than held through it and charged. Requires
  `entry_timestamp`/`long_exit_timestamp`/`short_exit_timestamp` just like
  the swap-cost parameters do.

Note: any nonzero swap-cost parameter, or `flatten_before_rollover=True`,
requires all three of `entry_timestamp`, `long_exit_timestamp`, and
`short_exit_timestamp` to be provided (all the same length as
`positions`) — omitting them raises `ValueError`.

#### Return value: `BacktestResult`

A `dataclasses.dataclass` with these fields:

- **`n_rows`** (`int`) — total number of input rows (`len(positions)`),
  including flat/skipped rows.
- **`n_trades`** (`int`) — number of rows that actually resulted in a
  trade (nonzero sized position, after any rollover flattening).
- **`n_flattened_for_rollover`** (`int`) — number of rows that would have
  traded but were forced flat by `flatten_before_rollover=True`. Always
  `0` if that option is off.
- **`win_rate`** (`float`) — fraction of trades with strictly positive net
  P&L (`0.0` if there were no trades, rather than a division by zero).
- **`gross_pnl_pct`** (`float`) — sum of per-trade P&L before costs, in
  percent.
- **`cost_pct`** (`float`) — sum of per-trade spread + swap cost, in
  percent.
- **`net_pnl_pct`** (`float`) — `gross_pnl_pct - cost_pct`, summed across
  all trades.
- **`per_trade_net_pnl_pct`** (`np.ndarray[float]`) — one entry per trade
  (length `n_trades`, not `n_rows`) giving that trade's own net P&L in
  percent. Kept as a full array rather than collapsed to an aggregate so
  callers can spot patterns an aggregate hides — e.g. a few large wins
  masking many small losses.

### Position sizing from volatility: `position_size_from_realized_volatility`

```python
from trade_simulator.backtest import position_size_from_realized_volatility

sizes = position_size_from_realized_volatility(
    realized_volatility,
    target_volatility,
    max_size=1.0,
)
```

- **`realized_volatility`** — `np.ndarray[float]` of length `n`. Backward-
  looking, already-observed volatility (e.g. a trailing average of per-bar
  high-low range) — not a prediction. Must be non-negative; raises
  `ValueError` otherwise.
- **`target_volatility`** — `float`. The volatility level you want each
  position scaled to hit.
- **`max_size`** — `float`, default `1.0`. Upper clip on the returned size.
  Also the size assigned when `realized_volatility` is exactly `0` (e.g. a
  dead/illiquid stretch) — treated as "no recent risk observed," the
  least-wrong finite answer, rather than dividing by zero.

Returns an `np.ndarray[float]` of length `n`, each entry
`clip(target_volatility / realized_volatility, 0, max_size)` — suitable to
pass straight into `simulate_trades`' `position_size` argument.

### Counting rollovers: `count_rollovers_crossed`

```python
from trade_simulator.backtest import count_rollovers_crossed

n = count_rollovers_crossed(entry_ts, exit_ts)
```

- **`entry_ts`** — `float`. A single Unix timestamp (seconds since epoch).
- **`exit_ts`** — `float`. A single Unix timestamp, `>= entry_ts`.

Returns an `int`: the number of 5pm America/New_York rollover boundaries
strictly after `entry_ts` and at-or-before `exit_ts` — i.e. how many
nights a position held over that window would actually be charged swap
for. DST-aware (defined in local NY wall-clock time, not a fixed UTC
offset), since an hour's error here is the difference between being
charged a night's swap or not. `simulate_trades` calls this once per row
internally when swap cost or `flatten_before_rollover` is used — most
callers won't need to call it directly.

### Portfolio-level analysis

`src/trade_simulator/portfolio.py` answers the question that a single
instrument's backtest raises: what happens trading several validated
instruments at once? Do their trades cluster on the same days (shared
risk) or spread out (real diversification)?

```python
from trade_simulator.portfolio import (
    bucket_trades_by_day,
    combine_portfolio_daily_pnl,
    sharpe_ratio,
    max_drawdown,
    pairwise_correlation,
)
```

#### `bucket_trades_by_day(entry_timestamp, net_pnl_pct)`

- **`entry_timestamp`** — `np.ndarray[float]` of length `n`, Unix
  timestamps, one per closed trade (e.g. `BacktestResult` doesn't return
  this directly — track your trades' own entry timestamps alongside
  `per_trade_net_pnl_pct`, filtered to the same trade rows).
- **`net_pnl_pct`** — `np.ndarray[float]` of length `n`, that trade's net
  P&L in percent (e.g. `BacktestResult.per_trade_net_pnl_pct`).

Sums `net_pnl_pct` into one value per calendar day in
America/New_York (a common rollover/session convention), returning a
`pandas.Series` indexed by `datetime.date`. A day with no trades simply
has no entry in the series — callers combining multiple instruments should
reindex/fill with `0.0` over their union of dates rather than assume every
instrument traded every day (`combine_portfolio_daily_pnl` and
`pairwise_correlation`, below, do this for you). Raises `ValueError` if
the two arguments aren't the same length; returns an empty `Series` for
empty input.

#### `combine_portfolio_daily_pnl(daily_pnl_by_pair, weights)`

- **`daily_pnl_by_pair`** — `dict[str, pandas.Series]`. Each value is one
  instrument's own daily P&L series, as produced by `bucket_trades_by_day`
  — keyed by an instrument label of your choosing (e.g. `"USD/CHF"`).
- **`weights`** — `dict[str, float]`. Capital allocation per instrument,
  keyed by the same labels as `daily_pnl_by_pair` (e.g.
  `{"USD/CHF": 0.5, "USD/JPY": 0.5}`). Raises `ValueError` if any key in
  `daily_pnl_by_pair` is missing from `weights`.

Returns a single `pandas.Series` (indexed by date) — each instrument's
daily P&L scaled by its weight and summed, over the union of every date
any instrument traded. A day one instrument didn't trade contributes
`0.0` for that instrument (the portfolio was still fully allocated that
day, just not earning/losing on that instrument), not a gap.

#### `sharpe_ratio(daily_pnl, periods_per_year=252)`

- **`daily_pnl`** — `pandas.Series[float]`. A daily P&L series, e.g. from
  `bucket_trades_by_day` or `combine_portfolio_daily_pnl`.
- **`periods_per_year`** — `int`, default `252` (standard trading-day
  count). Used to annualize: the ratio is scaled by
  `sqrt(periods_per_year)`.

Returns a `float`: `mean(daily_pnl) / std(daily_pnl, ddof=1) *
sqrt(periods_per_year)`. This is **not** excess-of-risk-free — every P&L
figure here is already a net-of-cost return, not compared against a
risk-free benchmark. Returns `nan` if there are fewer than 2 days of data
or the series has zero variance (rather than dividing by zero).

#### `max_drawdown(daily_pnl)`

- **`daily_pnl`** — `pandas.Series[float]`. Same shape as for
  `sharpe_ratio`.

Returns a `float`: the largest peak-to-trough decline in the
**cumulative** P&L series (`daily_pnl.cumsum()`), as a positive number —
e.g. `12.5` means a 12.5-percentage-point drawdown at the worst point.
Returns `0.0` for an empty series.

#### `pairwise_correlation(daily_pnl_by_pair)`

- **`daily_pnl_by_pair`** — `dict[str, pandas.Series]`, same shape as for
  `combine_portfolio_daily_pnl`.

Returns a `pandas.DataFrame` correlation matrix between instruments' daily
P&L series, over the union of all dates any instrument traded (missing
days filled with `0.0` — a day one instrument sat out is a real,
informative "no P&L" data point for the correlation, not a gap to drop).
Low/negative off-diagonal correlation is the signature of real
diversification; a correlation near `+1` means two instruments are
effectively making the same bet.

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
- Single-instrument trade simulation (`src/trade_simulator/backtest.py`):
  entries/exits, spread cost, optional swap/rollover cost, position sizing —
  producing per-trade and aggregate P&L.
- Portfolio-level analysis (`src/trade_simulator/portfolio.py`) across multiple
  instruments: bucketing per-trade P&L into daily P&L, Sharpe ratio, max
  drawdown, and pairwise correlation between instruments' daily P&L (the
  diversification signature).

Deliberately **out of scope**, and expected to stay in whichever project
trains the model instead: prediction-to-position adapters tied to a
specific label scheme (e.g. a 3-class softmax convention), live data-source
lookups (swap rates, InfluxDB, broker APIs), and model-registry/experiment-
tracking glue (e.g. MLflow). Those are consumer-side concerns, not
simulator concerns.

## Generality beyond forex

Despite the name, the core P&L/backtest math is asset-agnostic — plain
percentage returns and raw price units, with no pip, lot-size, or leverage
conventions anywhere. `position_size_from_realized_volatility` and all of
`portfolio.py` (Sharpe, drawdown, correlation, weighted combination) are
standard cross-asset portfolio math.

The one genuinely FX-specific piece is the swap/rollover model:
`count_rollovers_crossed` and the swap-cost logic in `backtest.py` hardcode
a 5pm America/New_York, DST-aware daily boundary (the standard FX/CFD
broker overnight-swap convention) as constants, not parameters; `portfolio.
bucket_trades_by_day` uses that same timezone as its "trading day"
boundary. Reusing this simulator for an instrument with a different session
convention (exchange trading hours, a 24/7 crypto venue with no swap
concept at all) would mean changing those hardcoded constants, not just
swapping in different input data.

Also note "rollover" here means the FX nightly swap charge, not a futures
contract-to-contract rollover — the two share a name but not a mechanism,
so don't reach for `count_rollovers_crossed`/`flatten_before_rollover`
expecting futures-style contract rolling.

## License

MIT — see `LICENSE`.
