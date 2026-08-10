# AGENTS.md

Guidance for AI coding assistants (and future human contributors) working in
this repo.

## What this is

A cost-aware trade backtest simulator, intentionally decoupled from any
specific model, training pipeline, or data source. See `README.md` for the
full design rationale.

## Current status

The extraction is done. `src/trade_simulator/backtest.py` and
`src/trade_simulator/portfolio.py` were pulled out of a sibling project's
`forex_strategy.backtest`/`forex_strategy.portfolio` modules (a cost-aware
trade simulator originally built inside a longer-running forex
pair-screening investigation), with `count_rollovers_crossed` copied in as a
small, dependency-free function rather than imported from that project.
`predicted_classes_to_positions` deliberately did NOT move — it hard-codes a
specific 3-class labeling convention and stayed behind as glue code in
`forex_strategy.backtest`. See the design principles below for why.

The sibling project (`forex-strategy`, and the forex-ML scripts that call
into it) now depends on this repo as an editable path dependency and calls
`trade_simulator.backtest.simulate_trades`/`trade_simulator.portfolio.*`
directly, alongside its own `forex_strategy.backtest.predicted_classes_to_positions`.

## Design principles to preserve going forward

- **The seam is `positions`, not predictions.** The simulator takes an
  already-decided directional call per row (`+1`/`0`/`-1`, or a sized
  equivalent) plus that instrument's own returns/spread/price for the same
  rows. It must never gain a dependency on a specific model's output shape
  (e.g. an N-class softmax convention, a particular label encoding). Any
  such translation is the calling code's responsibility, and belongs in
  whichever project trains that model — not here.
- **No live data-source dependencies.** No InfluxDB, no broker API, no
  MLflow model registry. If a function needs live swap rates, exchange
  rates, or a fetched model artifact, it's out of scope for this repo — take
  those as plain arguments instead.
- **Keep the surface area small.** Simulation (entries/exits, spread and
  swap cost, position sizing, per-trade and aggregate P&L) and
  portfolio-level analysis (bucketing per-trade P&L into daily P&L, Sharpe,
  max drawdown, pairwise correlation) are the whole scope. Resist absorbing
  project-specific glue code (e.g. a particular labeling scheme's
  prediction-to-position adapter) even when it would make one call site more
  convenient — that convenience is exactly what re-introduces the coupling
  this repo exists to avoid.

## Forex-specific vs. generalizable

The core `simulate_trades` P&L/cost math is asset-agnostic (plain
percentages, no pip/lot-size/leverage conventions) and could plausibly back
other instruments. The swap/rollover model is the exception: it hardcodes a
5pm America/New_York, DST-aware daily boundary as constants
(`_ROLLOVER_HOUR_NY`, `_NY_TZ` in `src/trade_simulator/backtest.py`; the same timezone again in
`portfolio.bucket_trades_by_day`'s day-boundary), not as parameters. If this
repo ever needs to support a different session/rollover convention, expect
to parameterize those constants rather than assume they generalize as-is.

Also: "rollover" here is the FX nightly swap charge, not a futures
contract-to-contract rollover. Don't conflate the two if extending this
code toward other asset classes — `count_rollovers_crossed` and
`flatten_before_rollover` model the former only.

## Layout

`src/trade_simulator/` (a src layout, not a flat layout) holds the
importable package; `tests/` sits outside it at the repo root. The import
name (`trade_simulator`) is unaffected by this — `from trade_simulator.
backtest import simulate_trades` works the same either way once the
package is installed (editable or otherwise). The src layout exists so
`pytest`/`mypy` exercise the installed distribution rather than silently
falling back to importing the working-tree directory when run from the
repo root — a flat layout can mask packaging bugs (missing files, a stale
build) that this layout forces you to catch.

## Conventions

- Update `CHANGELOG.md` (Keep a Changelog format) under `[Unreleased]` for
  any code change, describing what and why.
- Prefer plain numpy/pandas inputs and outputs over project-specific types,
  so the simulator stays usable from any caller without needing to import
  this repo's internals to construct arguments.
- Before committing, run `ruff check .`, `ruff format --check .`, `mypy
  src/trade_simulator`, and `pytest` — all four are enforced in CI
  (`.github/workflows/ci.yml`) on every push/PR, and any code change should
  keep them passing (mypy runs in `strict` mode; see `[tool.mypy]` and
  `[tool.ruff.lint]` in `pyproject.toml`). New/changed functions need type
  hints on every parameter and return value to satisfy strict mode — there
  is no partial-typing escape hatch here.
