"""
pfe/core/strategy.py — CORE LAYER: the team's strategy B1, "Inflation-Aware Minimum Variance Pension Allocation
under Regulatory Constraints" (RULE_CARD.md R1–R8; source: docs/brief/B1 — Rule Card- Investment Strategy).

Signal at the close of a decision month t, from the previous `lookback` monthly returns (information known at t):
  * Σ = covariance of NOMINAL monthly returns — Ledoit & Wolf (2004) shrinkage towards the constant-correlation
        matrix ("Honey, I Shrunk the Sample Covariance Matrix"); the sample covariance is the comparison;
  * μ = historical real mean: mean over the same months of (1 + r) / (1 + π) − 1 (Fisher, exact);
  * w = argmin wᵀΣw  subject to  Σw = 1, w ≥ 0 (no short positions, no borrowing), μᵀw ≥ floor (default 0:
        expected real return ≥ 0), over the funds the saver may hold (open to transfers, enough history);
  * no feasible w  ->  Do Nothing: the current allocation is kept.
Position: the new weights hold from month t + 1 + execution_delay; between decisions they drift with the returns.
Re-assessment once a year (the law limits how often the manager can be changed). Turnover is one-way,
½·Σ|w_new − w_old|; the net return of the transfer month is gross − c · turnover.
Benchmarks (R6): 100% ENPF/NBK (Do Nothing), equal weight, global minimum variance (no inflation constraint).

Pure functions: numpy / pandas in, numbers out. Formulas: docs/METHODS.md §Strategy.
"""

import itertools
import math

import numpy as np
import pandas as pd

from pfe.core import metrics

MONTHS_PER_YEAR = 12
METHODS = ("constrained", "gmv", "equal", "benchmark")


# =====================================================================
# 1. Risk: covariance of monthly returns
# =====================================================================

def sample_cov(x) -> np.ndarray:
    """Sample covariance matrix (n − 1) of a T × N array of returns."""
    return np.atleast_2d(np.cov(np.asarray(x, dtype=float), rowvar=False, ddof=1))


def ledoit_wolf_cc(x) -> tuple[np.ndarray, float]:
    """
    Ledoit & Wolf (2004), "Honey, I Shrunk the Sample Covariance Matrix": Σ = δ·F + (1 − δ)·S.
      S = sample covariance (divided by T, as in the paper); F = constant-correlation target
      (F_ii = s_ii, F_ij = r̄·√(s_ii·s_jj), r̄ = average sample correlation);
      δ = max(0, min(1, κ / T)), κ = (π − ρ) / γ  (π, ρ, γ: the paper's estimators, Appendix B).
    Returns (Σ, δ). Same steps as the authors' published code (covCor).
    """
    x = np.asarray(x, dtype=float)
    t, n = x.shape
    y = x - x.mean(axis=0)
    s = y.T @ y / t
    var = np.diag(s).copy()
    if n == 1 or (var <= 0).any():          # one fund, or a fund that never moved: no correlation to shrink towards
        return s, 0.0
    sd = np.sqrt(var)
    corr = s / np.outer(sd, sd)
    rbar = (corr.sum() - n) / (n * (n - 1))
    f = rbar * np.outer(sd, sd)
    np.fill_diagonal(f, var)
    y2 = y ** 2
    pi_mat = y2.T @ y2 / t - s ** 2                       # π_ij = mean_t[(y_it·y_jt − s_ij)²]
    pi_hat = pi_mat.sum()
    theta = (y ** 3).T @ y / t - var[:, None] * s         # θ_ii,ij = mean_t[(y_it² − s_ii)(y_it·y_jt − s_ij)]
    off = ~np.eye(n, dtype=bool)
    rho_hat = np.trace(pi_mat) + rbar * (np.outer(1 / sd, sd) * theta)[off].sum()
    gamma_hat = ((f - s) ** 2).sum()
    kappa = (pi_hat - rho_hat) / gamma_hat if gamma_hat > 0 else 0.0
    delta = float(min(1.0, max(0.0, kappa / t)))
    return delta * f + (1 - delta) * s, delta


# =====================================================================
# 2. Weights: minimum variance under constraints
# =====================================================================

def min_variance(cov, mu=None, floor: float = 0.0):
    """
    argmin wᵀΣw s.t. Σw = 1, w ≥ 0 and (if μ is given) μᵀw ≥ floor. Returns the weights, or None if no w qualifies.
    Exact for a handful of funds: every set of funds held and every on/off state of the μ constraint is solved
    as an equality-constrained problem (its KKT linear system); the feasible solution with the lowest variance
    is the optimum (the problem is convex, so its optimum is one of these candidates).
    """
    cov = np.asarray(cov, dtype=float)
    n = len(cov)
    mu = None if mu is None else np.asarray(mu, dtype=float)
    best_v, best_w = math.inf, None
    for k in range(1, n + 1):
        for held in itertools.combinations(range(n), k):
            idx = list(held)
            c = cov[np.ix_(idx, idx)]
            for active in ((False, True) if mu is not None else (False,)):
                rows, rhs = [np.ones(k)], [1.0]
                if active:
                    rows.append(mu[idx])
                    rhs.append(floor)
                a = np.vstack(rows)
                m = len(rows)
                kkt = np.block([[2 * c, a.T], [a, np.zeros((m, m))]])
                if np.linalg.cond(kkt) > 1e12:
                    continue
                ws = np.linalg.solve(kkt, np.concatenate([np.zeros(k), rhs]))[:k]
                if not np.all(np.isfinite(ws)) or ws.min() < -1e-10:
                    continue
                w = np.zeros(n)
                w[idx] = np.clip(ws, 0.0, None)
                w /= w.sum()
                if mu is not None and float(mu @ w) < floor - 1e-10:
                    continue
                v = float(w @ cov @ w)
                if v < best_v - 1e-15:
                    best_v, best_w = v, w
    return best_w


def portfolio_vol(w, cov) -> float:
    """Annual volatility of fixed weights: √(wᵀΣw) · √12 (Σ of monthly returns)."""
    w = np.asarray(w, dtype=float)
    return math.sqrt(max(float(w @ np.asarray(cov) @ w), 0.0)) * math.sqrt(MONTHS_PER_YEAR)


def real_mean(window: pd.DataFrame, pi: pd.Series) -> pd.Series:
    """Historical real mean per fund: mean of (1 + r) / (1 + π) − 1 over the window's months."""
    real = (1 + window).div(1 + pi.reindex(window.index), axis=0) - 1
    return real.mean()


def target_weights(window: pd.DataFrame, pi: pd.Series, method: str, covariance: str = "ledoit_wolf",
                   floor: float = 0.0) -> dict:
    """
    Target weights from one look-back window (rows = months, columns = funds the saver may hold).
    method: constrained (B1), gmv (no inflation constraint), equal (1/N). Never raises for an empty result:
    {"weights": {fund: w} | None, "feasible": bool, "mu_real": {...}, "cov": Σ, "shrinkage": δ, "funds": [...]}.
    """
    if method not in ("constrained", "gmv", "equal"):
        raise ValueError(f"method must be constrained, gmv or equal, not {method!r}")
    funds = list(window.columns)
    mu = real_mean(window, pi)
    x = window.to_numpy()
    cov, delta = ledoit_wolf_cc(x) if covariance == "ledoit_wolf" else (sample_cov(x), 0.0)
    if method == "equal":
        w = np.full(len(funds), 1.0 / len(funds))
    else:
        w = min_variance(cov, mu.to_numpy() if method == "constrained" else None, floor)
    return {"funds": funds, "weights": None if w is None else dict(zip(funds, map(float, w))),
            "feasible": w is not None, "mu_real": {k: float(v) for k, v in mu.items()},
            "cov": cov, "shrinkage": delta}


# =====================================================================
# 3. Which funds, which months
# =====================================================================

def eligible(rets: pd.DataFrame, t, lookback: int, min_history: int) -> list:
    """Funds with a return in every month of the look-back window ending at t and ≥ min_history months up to t."""
    upto = rets.loc[rets.index <= t]
    window = upto.tail(lookback)
    if len(window) < lookback:
        return []
    return [k for k in rets.columns if window[k].notna().all() and upto[k].notna().sum() >= min_history]


def decision_months(first, last, every: int = 12) -> list:
    """Decision months first, first + every, … up to last (inclusive)."""
    first, last = pd.Period(first, freq="M"), pd.Period(last, freq="M")
    out, t = [], first
    while t <= last:
        out.append(t)
        t = t + every
    return out


# =====================================================================
# 4. Month-by-month run of one portfolio
# =====================================================================

def simulate(rets: pd.DataFrame, pi: pd.Series, benchmark: str, decisions: list, method: str, lookback: int,
             min_history: int, covariance: str = "ledoit_wolf", delay: int = 0, floor: float = 0.0) -> dict:
    """
    One portfolio, starting from 100% `benchmark` (the saver's current allocation) at the first effective month.
    rets: monthly returns, one column per fund (NaN = no data); only months in `rets` are used, so the caller
    decides where the history ends (the test period stays closed until the team opens it).
    Returns {"frame": month -> gross, turnover, w_<fund> (weights held during the month),
             "decisions": [{decision, effective, weights, feasible, executed, turnover}]}.
    """
    if method not in METHODS:
        raise ValueError(f"method must be one of {METHODS}")
    funds = list(rets.columns)
    pending = {}
    for t in decisions:
        eff = t + 1 + delay
        if method == "benchmark":
            d = {"weights": {benchmark: 1.0}, "feasible": True}
        else:
            keys = eligible(rets, t, lookback, min_history)
            if not keys:
                d = {"weights": None, "feasible": False}
            else:
                window = rets.loc[rets.index <= t, keys].tail(lookback)
                d = target_weights(window, pi, method, covariance, floor)
        pending[eff] = {"decision": str(t), "effective": str(eff), "weights": d["weights"], "feasible": d["feasible"]}

    w = pd.Series(0.0, index=funds)
    w[benchmark] = 1.0
    rows, log = [], []
    first = min(pending) if pending else None
    for m in rets.index:
        if first is None or m < first:
            continue
        turnover = 0.0
        if m in pending:
            d = pending[m]
            if d["feasible"]:                                          # otherwise Do Nothing: keep the drifted weights
                new = pd.Series(0.0, index=funds)
                for k, v in d["weights"].items():
                    new[k] = v
                turnover = 0.5 * float((new - w).abs().sum())
                w = new
            log.append({**d, "executed": bool(d["feasible"] and turnover > 1e-12), "turnover": turnover})
        r = rets.loc[m]
        held = w[w > 0].index
        if r[held].isna().any():
            raise ValueError(f"{m}: no return for a fund held ({list(r[held][r[held].isna()].index)})")
        r = r.fillna(0.0)
        gross = float((w * r).sum())
        rows.append({"month": m, "gross": gross, "turnover": turnover, **{f"w_{k}": float(w[k]) for k in funds}})
        w = w * (1 + r) / (1 + gross)                                  # weight drift until the next transfer
    frame = pd.DataFrame(rows).set_index("month") if rows else pd.DataFrame(columns=["gross", "turnover"])
    return {"frame": frame, "decisions": log}


def net_returns(frame: pd.DataFrame, c: float) -> pd.Series:
    """Net monthly return: gross − c · one-way turnover (cost only in the months a transfer happens)."""
    return (frame["gross"] - c * frame["turnover"]).rename("net")


def turnover_per_year(frame: pd.DataFrame) -> float:
    """Sum of one-way turnover per year of the run."""
    return float(frame["turnover"].sum() / (len(frame) / MONTHS_PER_YEAR))


def run_portfolios(rets: pd.DataFrame, pi: pd.Series, benchmark: str, decisions: list, cfg: dict,
                   lookback: int | None = None, covariance: str | None = None) -> dict:
    """The strategy and its three benchmarks (R6) on the same months, with the same decision dates."""
    spec = {"strategy": "constrained", "benchmark": "benchmark", "equal": "equal", "gmv": "gmv"}
    lb = lookback or cfg["lookback"]
    cov = covariance or cfg["covariance"]
    return {name: simulate(rets, pi, benchmark, decisions, method, lb, cfg["min_history"], cov,
                           cfg["execution_delay"], cfg["real_floor"])
            for name, method in spec.items()}


# =====================================================================
# 5. Measures of one run
# =====================================================================

def summary(ret: pd.Series, rf: pd.Series, pi: pd.Series, amount: float | None = None) -> dict:
    """Headline and additional indicators (Product Card): volatility first, then real CAGR, drawdown, Sharpe, Sortino."""
    rf, pi = rf.reindex(ret.index), pi.reindex(ret.index)
    x = metrics.excess(ret, rf)
    sr = metrics.sharpe(x)
    out = {"vol": metrics.annual_vol(ret), "real_cagr": metrics.cagr(metrics.real_returns(ret, pi)),
           "cagr": metrics.cagr(ret), "mdd": metrics.max_drawdown(ret), "sharpe": sr,
           "sharpe_se": metrics.sharpe_se(sr, len(ret)), "sortino": metrics.sortino(x), "months": len(ret)}
    if amount is not None:
        out["final_kzt"] = float(metrics.wealth_path(ret, amount).iloc[-1])
    return out


def objectives(strategy: dict, benchmark: dict) -> dict:
    """R8, the two economic objectives (the verdict wording is the team's): lower volatility than 100% ENPF/NBK,
    and a net real CAGR ≥ 0."""
    return {"vol_below_benchmark": bool(strategy["vol"] < benchmark["vol"]),
            "real_cagr_nonnegative": bool(strategy["real_cagr"] >= 0)}


def held_share(frame: pd.DataFrame, benchmark: str) -> float:
    """Average share held with private managers (1 − weight of ENPF/NBK)."""
    return float(1 - frame[f"w_{benchmark}"].mean())
