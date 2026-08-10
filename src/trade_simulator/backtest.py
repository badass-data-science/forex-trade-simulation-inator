"""Cost-aware trade simulation: given a per-row directional call (already
decided by whatever upstream process produced it -- a classifier, a
regression threshold, a rule-based system, a human) plus that instrument's
own returns, spread, and price, simulate P&L net of trading cost.

This module has no notion of "model" or "prediction" -- `simulate_trades`
takes `positions` as a plain array and does not care how it was produced.
Translating a specific model's output into `positions` is the calling
code's job.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from zoneinfo import ZoneInfo

import numpy as np

_NY_TZ = ZoneInfo("America/New_York")
_ROLLOVER_HOUR_NY = 17


def count_rollovers_crossed(entry_ts: float, exit_ts: float) -> int:
    """Number of 5pm America/New_York rollover boundaries strictly after entry_ts
    and at-or-before exit_ts -- i.e. how many nights this holding period would
    actually be charged swap for. DST-aware -- an hour's error here is the
    difference between being charged a night's swap or not, not just a soft
    diurnal-pattern approximation."""
    entry_dt = datetime.datetime.fromtimestamp(entry_ts, tz=_NY_TZ)
    exit_dt = datetime.datetime.fromtimestamp(exit_ts, tz=_NY_TZ)

    candidate = entry_dt.replace(hour=_ROLLOVER_HOUR_NY, minute=0, second=0, microsecond=0)
    if candidate <= entry_dt:
        candidate += datetime.timedelta(days=1)

    count = 0
    while candidate <= exit_dt:
        count += 1
        candidate += datetime.timedelta(days=1)
    return count


@dataclass
class BacktestResult:
    n_rows: int
    n_trades: int
    n_flattened_for_rollover: int
    win_rate: float
    gross_pnl_pct: float
    cost_pct: float
    net_pnl_pct: float
    per_trade_net_pnl_pct: np.ndarray


def position_size_from_realized_volatility(
    realized_volatility: np.ndarray,
    target_volatility: float,
    max_size: float = 1.0,
) -> np.ndarray:
    """Standard inverse-volatility-targeting: size = clip(target_volatility /
    realized_volatility, 0, max_size). Scales a trade down when recent realized
    volatility is running above `target_volatility`, and up (capped at
    `max_size`) when it's running below. `realized_volatility` is expected to be
    real, already-observed backward-looking data (e.g. a trailing average of
    per-bar high-low range), not a prediction. A realized_volatility of exactly
    0 (e.g. a dead/illiquid stretch) sizes at `max_size` rather than dividing by
    zero -- there was no recent risk observed, not infinite headroom, but
    `max_size` is the least-wrong finite answer here."""
    realized_volatility = np.asarray(realized_volatility, dtype=float)
    if realized_volatility.size and realized_volatility.min() < 0:
        raise ValueError("realized_volatility must be non-negative")
    with np.errstate(divide="ignore"):
        size = np.where(realized_volatility > 0, target_volatility / realized_volatility, max_size)
    return np.clip(size, 0.0, max_size)


def simulate_trades(
    positions: np.ndarray,
    long_raw_return_pct: np.ndarray,
    short_raw_return_pct: np.ndarray,
    spread: np.ndarray,
    price: np.ndarray,
    *,
    position_size: np.ndarray | None = None,
    entry_timestamp: np.ndarray | None = None,
    long_exit_timestamp: np.ndarray | None = None,
    short_exit_timestamp: np.ndarray | None = None,
    long_swap_cost_pct_per_night: float = 0.0,
    short_swap_cost_pct_per_night: float = 0.0,
    flatten_before_rollover: bool = False,
) -> BacktestResult:
    """`positions`: +1 (long) / -1 (short) / 0 (flat) per row -- an already-decided
    directional call. This function has no opinion about how it was produced.

    Spread is charged as the full round-trip cost -- buying at ask and later
    selling at bid (or the reverse, for a short) costs one full spread-width
    relative to the mid price returns are measured from. The entry bar's spread
    stands in for both legs since an exit-bar spread isn't required as an input.

    `long_raw_return_pct`/`short_raw_return_pct` (and, if swap cost or
    flatten_before_rollover is used, `long_exit_timestamp`/`short_exit_timestamp`)
    are EACH SIDE'S OWN outcome for that row -- not a single merged "whichever
    side was predicted" value. This function selects the side matching each
    row's OWN `positions` sign (long_* for positions > 0, short_* otherwise)
    before computing P&L/cost, so a wrong-direction call (positions disagrees
    with what actually would have won) is priced using the TRUE outcome of the
    side actually taken, not the winning side's outcome as a stand-in. Passing
    the same array for both silently reproduces that mispricing -- pass each
    side's real value.

    Swap/rollover, if either swap-cost param is nonzero, is charged once per 5pm
    New York rollover boundary actually crossed between `entry_timestamp` and
    the row's own side's exit timestamp (via `count_rollovers_crossed` --
    DST-aware, not a fixed-UTC approximation), not once per bar held -- an
    intraday hold usually crosses zero rollovers. Direction matters: a long
    position is charged `long_swap_cost_pct_per_night`, a short position
    `short_swap_cost_pct_per_night` -- these are genuinely different,
    independently-signed real-world rates, not one rate mirrored with a flip, so
    passing the same value for both would silently misprice one side.
    `flatten_before_rollover=True` implements a "flatten by 5pm" rule instead of
    paying swap: any row whose holding period would cross a rollover is forced
    flat (skipped) rather than held through it and charged -- both swap-cost
    params and `flatten_before_rollover` require
    `entry_timestamp`/`long_exit_timestamp`/`short_exit_timestamp`.

    `position_size` (default: all ones) scales both P&L and cost proportionally,
    so a 0.3-size position produces 30% of a full-size position's P&L AND 30% of
    its cost, not a discounted cost at full P&L -- see
    `position_size_from_realized_volatility` for a volatility-gated source. Must
    be non-negative: it's a magnitude scaler, not a direction flip, and the
    long/short side selection above is keyed off `positions`' own sign, not
    `positions * position_size`'s -- a negative entry would silently price the
    row using the wrong side's true outcome (the same class of bug the
    long_*/short_* split exists to prevent), so it's rejected outright instead.

    `spread`/`price` are the raw (non-percentage) price-unit values.
    """
    n = len(positions)
    if not (len(long_raw_return_pct) == len(short_raw_return_pct) == len(spread) == len(price) == n):
        raise ValueError("positions/long_raw_return_pct/short_raw_return_pct/spread/price must all be the same length")

    if position_size is None:
        position_size = np.ones(n)
    elif len(position_size) != n:
        raise ValueError("position_size must be the same length as positions")
    elif np.any(position_size < 0):
        raise ValueError("position_size must be non-negative")

    needs_timestamps = (
        long_swap_cost_pct_per_night != 0.0 or short_swap_cost_pct_per_night != 0.0 or flatten_before_rollover
    )
    if needs_timestamps and (entry_timestamp is None or long_exit_timestamp is None or short_exit_timestamp is None):
        raise ValueError(
            "entry_timestamp, long_exit_timestamp, and short_exit_timestamp are required when "
            "long_swap_cost_pct_per_night or short_swap_cost_pct_per_night is set or "
            "flatten_before_rollover is True"
        )
    if needs_timestamps and not (
        len(entry_timestamp) == len(long_exit_timestamp) == len(short_exit_timestamp) == n  # type: ignore[arg-type]
    ):
        raise ValueError(
            "entry_timestamp/long_exit_timestamp/short_exit_timestamp must be the same length as positions"
        )

    raw_return_pct = np.where(positions > 0, long_raw_return_pct, short_raw_return_pct)

    if needs_timestamps:
        exit_timestamp = np.where(positions > 0, long_exit_timestamp, short_exit_timestamp)  # type: ignore[arg-type]
        n_rollovers = np.array(
            [
                count_rollovers_crossed(e, x)  # type: ignore[arg-type]
                for e, x in zip(entry_timestamp, exit_timestamp, strict=True)  # type: ignore[arg-type]
            ]
        )
    else:
        n_rollovers = np.zeros(n, dtype=int)

    sized_positions = positions * position_size

    n_flattened_for_rollover = 0
    if flatten_before_rollover:
        would_cross = n_rollovers > 0
        n_flattened_for_rollover = int(((positions != 0) & would_cross).sum())
        sized_positions = np.where(would_cross, 0.0, sized_positions)

    is_trade = sized_positions != 0
    abs_size = np.abs(sized_positions)
    gross_pnl_pct = sized_positions * raw_return_pct
    spread_cost_pct = np.where(is_trade, abs_size * 100.0 * spread / price, 0.0)
    swap_rate_per_row = np.where(positions > 0, long_swap_cost_pct_per_night, short_swap_cost_pct_per_night)
    swap_cost_pct = np.where(is_trade, abs_size * swap_rate_per_row * n_rollovers, 0.0)
    cost_pct = spread_cost_pct + swap_cost_pct
    net_pnl_pct = np.where(is_trade, gross_pnl_pct - cost_pct, 0.0)

    n_trades = int(is_trade.sum())
    per_trade = net_pnl_pct[is_trade]

    return BacktestResult(
        n_rows=n,
        n_trades=n_trades,
        n_flattened_for_rollover=n_flattened_for_rollover,
        win_rate=float((per_trade > 0).mean()) if n_trades else 0.0,
        gross_pnl_pct=float(gross_pnl_pct[is_trade].sum()) if n_trades else 0.0,
        cost_pct=float(cost_pct[is_trade].sum()) if n_trades else 0.0,
        net_pnl_pct=float(per_trade.sum()) if n_trades else 0.0,
        per_trade_net_pnl_pct=per_trade,
    )
