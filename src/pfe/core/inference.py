"""
pfe/core/inference.py — CORE LAYER: error bars and multiple-testing checks.

"No ratio without a standard error or interval" (brief §6 rule 4).
  * paired circular block bootstrap (E2; M² intervals on the Overview, F4);
  * Holm adjustment when 5 managers are compared with ENPF at once (F4);
  * expected best Sharpe of N noise rules (E7, Bailey & López de Prado);
  * break-even cost (E3).
Formulas: docs/METHODS.md. The Sharpe standard error (Lo) is pfe.core.metrics.sharpe_se.
"""

import math
from statistics import NormalDist

import numpy as np
import pandas as pd

MONTHS_PER_YEAR = 12
EULER_GAMMA = 0.5772156649015329


# ---------------------------------------------------------------------
# Paired circular block bootstrap
# ---------------------------------------------------------------------

def circular_block_indices(n: int, block: int, draws: int, seed: int) -> np.ndarray:
    """
    (draws x n) month indices. Each resample is built from blocks of `block` consecutive months
    starting at random positions, wrapping around the end (circular), cut to length n.
    The same indices are applied to every series, so pairs (rule, benchmark) stay together.
    """
    rng = np.random.default_rng(seed)
    n_blocks = math.ceil(n / block)
    starts = rng.integers(0, n, size=(draws, n_blocks))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    return idx.reshape(draws, -1)[:, :n]


def _sharpe_rows(x: np.ndarray) -> np.ndarray:
    """Annual Sharpe of each row of excess returns."""
    return x.mean(axis=1) / x.std(axis=1, ddof=1) * math.sqrt(MONTHS_PER_YEAR)


def _m2_rows(r: np.ndarray, b: np.ndarray, rf: np.ndarray) -> np.ndarray:
    """M² alpha of each row (same formula as pfe.core.metrics.m_squared)."""
    sigma_b = (b - rf).std(axis=1, ddof=1) * math.sqrt(MONTHS_PER_YEAR)
    return _sharpe_rows(r - rf) * sigma_b + rf.mean(axis=1) * MONTHS_PER_YEAR - b.mean(axis=1) * MONTHS_PER_YEAR


def _summary(point: float, dist: np.ndarray, level: float) -> dict:
    lo, hi = np.quantile(dist, [(1 - level) / 2, 1 - (1 - level) / 2])
    p = 2 * min((dist <= 0).mean(), (dist >= 0).mean())
    return {"point": float(point), "lo": float(lo), "hi": float(hi), "level": level,
            "p_value": float(min(1.0, p)), "zero_inside": bool(lo <= 0 <= hi)}


def sharpe_diff_interval(rule: pd.Series, bench: pd.Series, rf: pd.Series,
                         block: int, draws: int, seed: int, level: float = 0.90) -> dict:
    """E2: Sharpe(rule) - Sharpe(bench) on the same months, with a paired circular block bootstrap interval."""
    df = pd.concat({"r": rule, "b": bench, "rf": rf}, axis=1).dropna()
    r, b, f = (df[c].to_numpy() for c in ("r", "b", "rf"))
    point = _sharpe_rows((r - f)[None])[0] - _sharpe_rows((b - f)[None])[0]
    idx = circular_block_indices(len(df), block, draws, seed)
    dist = _sharpe_rows(r[idx] - f[idx]) - _sharpe_rows(b[idx] - f[idx])
    return {**_summary(point, dist, level), "months": len(df), "block": block, "draws": draws}


def m2_interval(r: pd.Series, b: pd.Series, rf: pd.Series,
                block: int, draws: int, seed: int, level: float = 0.90) -> dict:
    """M² alpha of a manager vs the benchmark with a paired circular block bootstrap interval."""
    df = pd.concat({"r": r, "b": b, "rf": rf}, axis=1).dropna()
    rr, bb, ff = (df[c].to_numpy() for c in ("r", "b", "rf"))
    point = _m2_rows(rr[None], bb[None], ff[None])[0]
    idx = circular_block_indices(len(df), block, draws, seed)
    dist = _m2_rows(rr[idx], bb[idx], ff[idx])
    return {**_summary(point, dist, level), "months": len(df), "block": block, "draws": draws}


def holm(p_values: dict) -> dict:
    """Holm step-down adjustment of several p-values (family-wise error). {name: p} -> {name: adjusted p}."""
    items = sorted(p_values.items(), key=lambda kv: kv[1])
    m, out, running = len(items), {}, 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min(1.0, (m - i) * p))
        out[k] = running
    return out


# ---------------------------------------------------------------------
# E7: best of N noise rules
# ---------------------------------------------------------------------

def expected_max_sharpe(n_trials: int, sr_std: float) -> float:
    """
    Expected maximum Sharpe among n_trials rules with true Sharpe 0 (Bailey & López de Prado):
    sr_std * [(1 - γ) Φ⁻¹(1 - 1/N) + γ Φ⁻¹(1 - 1/(N e))]. Check against the Week 11 slides.
    """
    if n_trials < 2:
        return 0.0
    z = NormalDist().inv_cdf
    return sr_std * ((1 - EULER_GAMMA) * z(1 - 1 / n_trials) + EULER_GAMMA * z(1 - 1 / (n_trials * math.e)))


# ---------------------------------------------------------------------
# E3: break-even cost
# ---------------------------------------------------------------------

def break_even_cost(gross_rule: pd.Series, bench: pd.Series, changes: pd.Series):
    """
    Cost c per unit of position change at which the rule's average monthly advantage over the
    benchmark disappears: mean(gross - bench) - c * mean(|Δpos|) = 0. None if the rule never trades.
    Definition (arithmetic mean advantage): DECISIONS #24.
    """
    df = pd.concat({"g": gross_rule, "b": bench, "d": changes}, axis=1).dropna()
    turnover = df["d"].mean()
    if turnover <= 0:
        return None
    return float((df["g"] - df["b"]).mean() / turnover)
