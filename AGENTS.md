# AGENTS.md

Guidance for AI coding assistants (and future human contributors) working in
this repo.

## What this is

A cost-aware trade backtest simulator, intentionally decoupled from any
specific model, training pipeline, or data source. See `README.md` for the
full design rationale.

## Current status

This repo is freshly scaffolded and does not yet contain the simulator code.
The code is being extracted from a sibling project's `forex_strategy.backtest`
module (a cost-aware trade simulator originally built inside a longer-running
forex pair-screening investigation) plus its companion portfolio-analysis
module. If you're picking this up before that extraction has happened, the
next real step is landing that code here, not building something new from
scratch.

## Design principles to preserve during extraction

These were deliberately settled before any code moved, specifically to keep
this repo reusable by tools that don't exist yet:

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

## Conventions

- Update `CHANGELOG.md` (Keep a Changelog format) under `[Unreleased]` for
  any code change, describing what and why.
- Prefer plain numpy/pandas inputs and outputs over project-specific types,
  so the simulator stays usable from any caller without needing to import
  this repo's internals to construct arguments.
