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
