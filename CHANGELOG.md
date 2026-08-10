# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- Repository scaffolding: README, MIT license, .gitignore, AGENTS.md, and
  this changelog.
- `trade_simulator.backtest`: `simulate_trades`, `BacktestResult`,
  `position_size_from_realized_volatility`, and `count_rollovers_crossed`,
  extracted from a sibling project's `forex_strategy.backtest` module.
  `predicted_classes_to_positions` deliberately did not move — see
  `AGENTS.md`.
- `trade_simulator.portfolio`: `bucket_trades_by_day`,
  `combine_portfolio_daily_pnl`, `sharpe_ratio`, `max_drawdown`,
  `pairwise_correlation`, extracted verbatim from the same sibling project
  (no changes needed — it never depended on anything outside this repo).
- Full test coverage for both modules ported alongside the code (36 tests).
- README "Generality beyond forex" section and a matching AGENTS.md section
  noting which parts of the simulator are asset-agnostic versus which
  hardcode FX-specific conventions (the 5pm America/New_York swap/rollover
  boundary), and flagging that "rollover" here means the FX nightly swap
  charge, not a futures contract-to-contract rollover.

### Changed

- README "Usage" section expanded from a single short example into full
  per-argument documentation (type, shape, meaning, and defaults) for every
  function in `trade_simulator.backtest` and `trade_simulator.portfolio`.
