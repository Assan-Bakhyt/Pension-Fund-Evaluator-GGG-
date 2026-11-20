"""
pfe/core/forecast.py — CORE LAYER: forward-looking SCENARIO from today (t = 0) to retirement
(instructor feedback F5, F6). Not a forecast guarantee and not part of the GA2 evidence pack.

Model (docs/METHODS.md §Forecast, DECISIONS #25):
  * monthly returns of the manager and of ENPF/NBK, and monthly inflation, are drawn TOGETHER
    (same months) by a circular block bootstrap of the historical window -> keeps their correlation
    and short-run persistence;
  * today's balance is split: `share` goes to the manager, the rest stays with ENPF/NBK;
  * every month: balances grow by that month's returns, then the contribution is credited to
    ENPF/NBK (new contributions are not transferred — simplification);
  * the contribution is salary × contribution rate, kept constant in REAL terms (it grows with the
    simulated inflation): wages are assumed to keep pace with prices, no real wage growth;
  * real values = nominal / simulated price level.
Pure functions: numpy in, numbers out.
"""

import math

import numpy as np
import pandas as pd

PERCENTILES = (5, 25, 50, 75, 95)


def block_bootstrap_paths(history_len: int, months: int, block: int, paths: int, seed: int) -> np.ndarray:
    """(paths x months) indices into the history: random blocks of `block` consecutive months, circular."""
    rng = np.random.default_rng(seed)
    n_blocks = math.ceil(months / block)
    starts = rng.integers(0, history_len, size=(paths, n_blocks))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % history_len
    return idx.reshape(paths, -1)[:, :months]


def simulate(balance: float, monthly_contribution: float, months: int, share: float,
             r_mgr: np.ndarray, r_enpf: np.ndarray, infl: np.ndarray,
             paths: int, seed: int, block: int) -> dict:
    """
    Simulate `paths` futures of `months` months. Arrays r_mgr, r_enpf, infl are aligned monthly history.
    Returns month-by-month arrays (paths x months+1, month 0 = today) for:
      nominal, real (total balance), contributions (cumulative nominal), price (price level).
    """
    if months <= 0:
        raise ValueError("retirement must be after today")
    if not 0 <= share <= 1:
        raise ValueError("share must be between 0 and 1")
    idx = block_bootstrap_paths(len(r_mgr), months, block, paths, seed)
    rm, re, pi = r_mgr[idx], r_enpf[idx], infl[idx]
    mgr = np.full(paths, balance * share)
    enpf = np.full(paths, balance * (1 - share))
    price = np.ones(paths)
    contrib = np.zeros(paths)
    nominal = np.empty((paths, months + 1))
    real = np.empty((paths, months + 1))
    cum_contrib = np.empty((paths, months + 1))
    prices = np.empty((paths, months + 1))
    nominal[:, 0], real[:, 0], cum_contrib[:, 0], prices[:, 0] = balance, balance, 0.0, 1.0
    for t in range(months):
        price = price * (1 + pi[:, t])
        c = monthly_contribution * price                  # constant in real terms
        mgr = mgr * (1 + rm[:, t])
        enpf = enpf * (1 + re[:, t]) + c
        contrib = contrib + c
        nominal[:, t + 1] = mgr + enpf
        real[:, t + 1] = (mgr + enpf) / price
        cum_contrib[:, t + 1] = contrib
        prices[:, t + 1] = price
    return {"nominal": nominal, "real": real, "contributions": cum_contrib, "price": prices}


def percentile_table(values: np.ndarray, step: int = 12, age: int = 0) -> list[dict]:
    """Percentiles across paths every `step` months (and at the last month), with the saver's age then."""
    months = values.shape[1] - 1
    cols = sorted(set(list(range(0, months + 1, step)) + [months]))
    q = np.percentile(values[:, cols], PERCENTILES, axis=0)
    return [{"month": m, "age": age + m // 12, **{f"p{p}": float(q[i, j]) for i, p in enumerate(PERCENTILES)}}
            for j, m in enumerate(cols)]


def scenario(balance: float, salary: float, contribution_rate: float, age: int, retire_age: int, share: float,
             history: pd.DataFrame, paths: int, seed: int, block: int) -> dict:
    """
    Two options on the SAME simulated months (common random numbers): everything with ENPF/NBK,
    and `share` of today's balance with the manager. `history` columns: r_mgr, r_enpf, infl.
    """
    months = (retire_age - age) * 12
    contribution = salary * contribution_rate
    arrays = [history[c].to_numpy() for c in ("r_mgr", "r_enpf", "infl")]
    out = {"months": months, "monthly_contribution": contribution, "history_months": len(history),
           "history_from": str(history.index[0]), "history_to": str(history.index[-1]), "options": {}}
    for name, s in (("enpf_only", 0.0), ("with_manager", share)):
        sim = simulate(balance, contribution, months, s, *arrays, paths=paths, seed=seed, block=block)
        final_nom, final_real = sim["nominal"][:, -1], sim["real"][:, -1]
        out["options"][name] = {
            "share": s,
            "nominal": percentile_table(sim["nominal"], age=age),
            "real": percentile_table(sim["real"], age=age),
            "final_nominal": {f"p{p}": float(np.percentile(final_nom, p)) for p in PERCENTILES},
            "final_real": {f"p{p}": float(np.percentile(final_real, p)) for p in PERCENTILES},
            "contributions_nominal_median": float(np.median(sim["contributions"][:, -1])),
            "contributions_real": float(contribution * months),
            # Where the median balance comes from: today's balance + contributions + investment growth.
            # Growth is computed per path (final − balance − that path's contributions), then its median.
            "growth_nominal_median": float(np.median(final_nom - balance - sim["contributions"][:, -1])),
            "growth_real_median": float(np.median(final_real - balance - contribution * months)),
        }
    return out


def closed_form_future_value(balance: float, contribution: float, monthly_return: float, months: int) -> float:
    """Lump sum plus contributions paid at the end of each month, constant return (known-answer tests)."""
    g = (1 + monthly_return) ** months
    annuity = months if monthly_return == 0 else (g - 1) / monthly_return
    return balance * g + contribution * annuity
