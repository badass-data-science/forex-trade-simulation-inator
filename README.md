# forex-trade-simulation-inator

A cost-aware trade backtest simulator, deliberately isolated from any
particular model, training pipeline, or data source.

## Status

Newly scaffolded. The actual simulator code is being extracted from a
sibling project (`forex-strategy`, part of a longer-running forex
pair-screening investigation) and has not landed here yet — this repo
currently holds only project scaffolding (license, changelog, contributor
guidance).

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

Planned scope, once extracted:
- Single-instrument trade simulation: entries/exits, spread cost, optional
  swap/rollover cost, position sizing — producing per-trade and aggregate
  P&L.
- Portfolio-level analysis across multiple instruments: bucketing per-trade
  P&L into daily P&L, Sharpe ratio, max drawdown, and pairwise correlation
  between instruments' daily P&L (the diversification signature).

Deliberately **out of scope**, and expected to stay in whichever project
trains the model instead: prediction-to-position adapters tied to a
specific label scheme (e.g. a 3-class softmax convention), live data-source
lookups (swap rates, InfluxDB, broker APIs), and model-registry/experiment-
tracking glue (e.g. MLflow). Those are consumer-side concerns, not
simulator concerns.

## License

MIT — see `LICENSE`.
