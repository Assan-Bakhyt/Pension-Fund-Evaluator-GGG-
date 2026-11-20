"""
pfe/core/backtest.py — CORE LAYER for GA2: signal -> position -> strategy returns -> costs.

Timing contract (brief §6 rule 1, B2):
  * signal[t]   uses only information available at the close of month t   (RULE_CARD.md R3)
  * position[t] = signal[t-1]  — the position is the LAGGED signal         (R4, R5)
  * the "out" part of the position earns r_out[t]: ENPF/NBK (the benchmark) or, for a cash rule,
    the risk-free rate (NBK base rate)                                       (B2)
  * cost[t]     = c * |position[t] - position[t-1]|, subtracted from the return (E3)

Pure functions, no data loading. The signal itself lives in pfe/core/rule.py (team, RED).
"""

import pandas as pd

MONTHS_PER_YEAR = 12


def position(sig: pd.Series) -> pd.Series:
    """Position held in month t = signal at the close of month t-1 (the first month has no position)."""
    return sig.shift(1).dropna()


def strategy_returns(pos: pd.Series, r_in: pd.Series, r_out: pd.Series) -> pd.Series:
    """Gross strategy return on the months where all three exist: pos * r_in + (1 - pos) * r_out."""
    df = pd.concat({"pos": pos, "in": r_in, "out": r_out}, axis=1).dropna()
    return (df["pos"] * df["in"] + (1 - df["pos"]) * df["out"]).rename("gross")


def position_changes(pos: pd.Series) -> pd.Series:
    """|pos_t - pos_{t-1}|; the first month counts as no change (the starting position is free)."""
    return pos.diff().abs().fillna(0.0)


def costs(pos: pd.Series, c: float) -> pd.Series:
    """Cost per month: c * |pos_t - pos_{t-1}| (c as a decimal: 0.005 = 0.5% per full switch)."""
    return (c * position_changes(pos)).rename("cost")


def net_returns(gross: pd.Series, cost: pd.Series) -> pd.Series:
    """Net strategy return = gross - cost, on the months of `gross`."""
    return (gross - cost.reindex(gross.index).fillna(0.0)).rename("net")


def time_in_market(pos: pd.Series) -> float:
    """Average share held in the "in" asset (1.0 = always in)."""
    return float(pos.mean())


def n_switches(pos: pd.Series) -> int:
    """Number of months in which the position changed."""
    return int((position_changes(pos) > 0).sum())


def turnover_per_year(pos: pd.Series) -> float:
    """Sum of |pos_t - pos_{t-1}| per year (one full switch in and out = 2.0). Definition: DECISIONS #23."""
    return float(position_changes(pos).sum() / (len(pos) / MONTHS_PER_YEAR))


def run(sig: pd.Series, r_in: pd.Series, r_out: pd.Series, c: float) -> pd.DataFrame:
    """Everything for one configuration, month by month: position, gross, cost, net."""
    pos = position(sig)
    gross = strategy_returns(pos, r_in, r_out)
    pos = pos.reindex(gross.index)
    cost = costs(pos, c)
    return pd.DataFrame({"position": pos, "gross": gross, "cost": cost, "net": net_returns(gross, cost)})
