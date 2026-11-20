"""
pfe/core/mix.py — CORE LAYER: the saver's pension mix (product v3 §5) — a HYPOTHETICAL historical
simulation, not a forecast, not advice, and NOT GA2 evidence (the Rule Lab rule is the team's).

Savings are split once, at the start of the window, between ENPF/NBK and one or several private managers
(the law allows several managers; config/pension_rules.yaml). ENPF/NBK receives the remainder.

  buy-and-hold (default):  W(t) = Σ_i w_i · Π_{τ≤t} (1 + r_i,τ);  r_mix,t = W(t) / W(t−1) − 1
  annual rebalancing:      every 12 months the parts are reset to the target weights
                           (no monthly option: changes are restricted — fact one_year_before_next_change)

Pure functions: pandas in, numbers out. Formulas: docs/METHODS.md §Pension mix.
"""

import numpy as np
import pandas as pd

from pfe.core import inference, metrics

TOL = 1e-9
DIVERSIFICATION_SHOWN = 0.0005     # below 0.05 pp a year the screen says "no real reduction"


class MixError(ValueError):
    """Weights the saver cannot have. `code`: negative | locked | over_100 | rebalance (the screen translates it)."""

    def __init__(self, message: str, code: str = "invalid"):
        super().__init__(message)
        self.code = code


def full_weights(ipm_weights: dict, benchmark: str, locked=frozenset()) -> dict:
    """
    {manager: weight} of the private managers -> {fund: weight} incl. the benchmark remainder.
    Weights >= 0, Σ <= 1; a locked manager (closed, age limit, no data) cannot receive a weight.
    """
    w = {k: float(v) for k, v in ipm_weights.items() if k != benchmark}
    bad = [k for k, v in w.items() if not np.isfinite(v) or v < -TOL]
    if bad:
        raise MixError(f"weights must be between 0 and 1: {bad}", "negative")
    blocked = sorted(k for k, v in w.items() if v > TOL and k in locked)
    if blocked:
        raise MixError(f"cannot receive savings for this saver: {blocked}", "locked")
    total = sum(w.values())
    if total > 1 + TOL:
        raise MixError(f"private managers add up to {total:.4f} > 1 (100%)", "over_100")
    w = {k: max(v, 0.0) for k, v in w.items() if v > TOL}
    return {benchmark: max(0.0, 1.0 - sum(w.values())), **w}


def from_percent(weights_pct: dict) -> dict:
    """{fund: % as typed (0–100)} -> {fund: share 0–1}."""
    return {k: float(v) / 100.0 for k, v in weights_pct.items()}


def to_percent(weights: dict, digits: int = 2) -> dict:
    """{fund: share} -> {fund: % rounded for display and for the input boxes}."""
    return {k: round(float(v) * 100.0, digits) for k, v in weights.items()}


def equal_split(keys, benchmark: str) -> dict:
    """Preset: the same weight for every given fund (the benchmark included if given)."""
    keys = list(dict.fromkeys(keys))
    if not keys:
        return {}
    return {k: 1.0 / len(keys) for k in keys if k != benchmark}


def buy_and_hold(rets: pd.DataFrame, weights: dict) -> pd.DataFrame:
    """Value of each part per 1 of starting savings (columns = funds with weight > 0)."""
    cols = [k for k, v in weights.items() if v > 0]
    grow = (1 + rets[cols]).cumprod()
    return grow.mul(pd.Series({k: weights[k] for k in cols}), axis=1)


def annual_rebalance(rets: pd.DataFrame, weights: dict, every: int = 12) -> pd.DataFrame:
    """Same, but the parts are reset to the target weights after every `every` months."""
    cols = [k for k, v in weights.items() if v > 0]
    w = pd.Series({k: weights[k] for k in cols})
    parts, value = [], w.copy()
    for i, (_, row) in enumerate(rets[cols].iterrows()):
        if i and i % every == 0:
            value = w * value.sum()
        value = value * (1 + row)
        parts.append(value.copy())
    return pd.DataFrame(parts, index=rets.index)


def mix_returns(parts: pd.DataFrame) -> pd.Series:
    """Monthly return of the whole mix from the value of its parts (starting value 1)."""
    total = parts.sum(axis=1)
    prev = total.shift(1)
    prev.iloc[0] = 1.0
    return total / prev - 1


def diversification_effect(rets: pd.DataFrame, weights: dict, r_mix: pd.Series) -> float:
    """(Σ w_i · σ_i) − σ_mix, annualised, starting weights. > 0: the mix swings less than its parts on average."""
    avg = sum(w * metrics.annual_vol(rets[k]) for k, w in weights.items() if w > 0)
    return avg - metrics.annual_vol(r_mix)


def correlation_matrix(rets: pd.DataFrame, keys) -> dict:
    keys = [k for k in keys if k in rets]
    c = rets[keys].corr()
    return {"keys": keys, "cells": [[{"value": float(c.loc[a, b]), "strength": float(abs(c.loc[a, b]))} for b in keys]
                                    for a in keys]}


def contributions(parts: pd.DataFrame, weights: dict, amount: float) -> list[dict]:
    """Tenge gained by each part: amount · (final value of the part − its starting weight). Sums to the total gain."""
    last = parts.iloc[-1]
    return [{"key": k, "weight": weights[k], "start_kzt": amount * weights[k], "end_kzt": amount * float(last[k]),
             "gain_kzt": amount * (float(last[k]) - weights[k])} for k in parts.columns]


def evaluate(rets: pd.DataFrame, rf: pd.Series, pi: pd.Series, weights: dict, benchmark: str, amount: float,
             rebalance: str, boot: dict) -> dict:
    """
    All outputs of the mix screen on the given months (rets: one column per fund, benchmark included).
    rebalance: "none" (buy-and-hold) or "annual".
    """
    if rebalance not in ("none", "annual"):
        raise MixError("rebalance must be 'none' or 'annual'", "rebalance")
    parts = buy_and_hold(rets, weights) if rebalance == "none" else annual_rebalance(rets, weights)
    r = mix_returns(parts)
    b = rets[benchmark]
    x = metrics.excess(r, rf)
    sr = metrics.sharpe(x)
    final = float(metrics.wealth_path(r, amount).iloc[-1])
    final_b = float(metrics.wealth_path(b, amount).iloc[-1])
    m2 = inference.m2_interval(r, b, rf, **boot)
    wf = metrics.worst_fall(r)
    return {
        "returns": r,
        "rebalance": rebalance,
        "final_kzt": final, "final_benchmark_kzt": final_b, "gain_vs_benchmark_kzt": final - final_b,
        "cumulative": metrics.cumulative_return(r), "cagr": metrics.cagr(r), "cagr_benchmark": metrics.cagr(b),
        "vol": metrics.annual_vol(r), "vol_benchmark": metrics.annual_vol(b),
        "mdd": metrics.max_drawdown(r), "mdd_benchmark": metrics.max_drawdown(b),
        "worst_fall": {"peak_month": None if wf["peak_month"] is None else str(wf["peak_month"]),
                       "bottom_month": str(wf["bottom_month"])},
        "recovery_months": metrics.recovery_months(r),
        "sharpe": sr, "sharpe_se": metrics.sharpe_se(sr, len(r)),
        "sharpe_benchmark": metrics.sharpe(metrics.excess(b, rf)),
        "m2": m2, "m2_magnitude": abs(m2["point"]),
        "real_cagr": metrics.cagr(metrics.real_returns(r, pi)),
        "real_cagr_benchmark": metrics.cagr(metrics.real_returns(b, pi)),
        "diversification": {"effect": (eff := diversification_effect(rets, weights, r)),
                            "meaningful": bool(eff > DIVERSIFICATION_SHOWN),
                            "weighted_avg_vol": sum(w * metrics.annual_vol(rets[k]) for k, w in weights.items() if w > 0),
                            "vol_mix": metrics.annual_vol(r)},
        "correlation": correlation_matrix(rets, [benchmark] + [k for k in rets.columns if k != benchmark]),
        "contributions": contributions(parts, weights, amount),
        "component_vol": {k: metrics.annual_vol(rets[k]) for k in rets.columns},
    }
