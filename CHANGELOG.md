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
- `src/trade_simulator/py.typed` (PEP 561 marker) so downstream type
  checkers treat this package's inline type hints as authoritative.
- PyPI-friendly `pyproject.toml` metadata: `readme`, `license`/
  `license-files`, `authors`, `keywords`, `classifiers`, and `[project.urls]`
  (Homepage/Repository/Changelog/Issues), plus an explicit
  `[tool.hatch.build.targets.sdist]` include list so the source
  distribution ships only package/test/doc files, not local dev cruft.
- `.github/workflows/ci.yml`: GitHub Actions workflow running `ruff check`,
  `ruff format --check`, `mypy` (strict), and `pytest` on every push/PR,
  across Python 3.11/3.12/3.13.
- `.pre-commit-config.yaml`: optional local pre-commit hooks running
  `ruff check --fix`, `ruff format`, and `mypy` before each commit.
- README "Development" section documenting the lint/format/type-check/test
  commands and pre-commit setup, plus CI/license/Python-version/mypy/ruff
  badges.
- `[tool.ruff.lint]` rule selection (`E`, `W`, `F`, `I`, `UP`, `B`, `C4`,
  `SIM`, `N`, `ARG`, `PT`, `PIE`, `PERF`, `RUF`) beyond the previous
  line-length-only config, plus `ruff format` as the enforced formatter.

### Changed

- README "Usage" section expanded from a single short example into full
  per-argument documentation (type, shape, meaning, and defaults) for every
  function in `trade_simulator.backtest` and `trade_simulator.portfolio`.
- Version set to `0.0.1` (was `0.1.0`) ahead of an eventual first PyPI
  release; not published to PyPI as part of this change.
- Moved the package from a flat layout (`trade_simulator/` at the repo
  root) to a src layout (`src/trade_simulator/`), and updated
  `pyproject.toml`'s wheel/sdist build targets and mypy config to match.
  The import name (`trade_simulator`) and its public API are unchanged.
- README installation instructions switched from `uv sync` to
  `pip install -e ".[dev]"`.
- Removed the `python_version = "3.11"` pin from `[tool.mypy]`. CI caught
  this: pinning forced mypy to reject PEP 695 `type` statement syntax in
  *any* file it parses, including third-party stub files -- numpy 2.5.2
  (resolved unpinned on the 3.12/3.13 CI jobs, while 3.11 fell back to
  2.4.6, numpy's last release with 3.11 wheels) ships stubs using that
  syntax, so the 3.12/3.13 jobs failed on numpy's own stubs, not on this
  repo's code. mypy now defaults to whichever interpreter runs it, matching
  each CI matrix entry.
- `[tool.mypy]` set to `strict = true` (previously only
  `ignore_missing_imports`/`warn_unused_ignores`); codebase already passed
  cleanly under strict mode, so this is a config tightening with no source
  changes needed beyond two `zip()`/comprehension type-ignore placements
  moved to the lines mypy actually attributes the error to (see below).
- Reformatted all of `src/` and `tests/` with `ruff format` (cosmetic only)
  and applied the new `[tool.ruff.lint]` rule set's two fixes: added
  `strict=True` to a bare `zip()` call in
  `src/trade_simulator/backtest.py`, and `match=` arguments on two
  `pytest.raises(ValueError)` calls in `tests/test_portfolio.py`.

### Removed

- `uv.lock` (now gitignored rather than tracked) — installation no longer
  documents `uv`, so there is no longer a reason to keep this repo's own
  lockfile in version control.
