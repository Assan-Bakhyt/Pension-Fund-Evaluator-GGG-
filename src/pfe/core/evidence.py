"""
pfe/core/evidence.py — CORE LAYER: the ONE place that assembles the numbers shown in the Rule Lab
AND written to evidence/ by scripts/make_evidence.py (GA2 cap on B4: product == evidence table).

Pure functions: DataFrames/Series in, plain dicts out (JSON-ready). No files, no formatting.
"""

import math

import pandas as pd

from pfe.core import backtest, inference, metrics

MONTHS_PER_YEAR = 12


# =====================================================================
# GA1 helpers (inputs and the specialists' table)
# =====================================================================

def saver_inputs(frame: pd.DataFrame, key: str, benchmark: str, cpi_col: str, rf_col: str) -> dict:
    """Monthly frame of levels -> dict of monthly series r (manager), b (benchmark), rf (risk-free), pi (inflation)."""
    return {
        "r": metrics.returns(frame[key].dropna()),
        "b": metrics.returns(frame[benchmark].dropna()),
        "rf": metrics.monthly_rf(frame[rf_col].dropna()),
        "pi": metrics.inflation(frame[cpi_col].dropna()),
    }


def metrics_row(ret: pd.Series, rf: pd.Series, pi: pd.Series) -> dict:
    """All course measures for one return series on the same months (decimals, unformatted)."""
    x = metrics.excess(ret, rf)
    sr = metrics.sharpe(x)
    return {
        "cagr": metrics.cagr(ret),
        "real_cagr": metrics.cagr(metrics.real_returns(ret, pi)),
        "vol": metrics.annual_vol(ret),
        "mdd": metrics.max_drawdown(ret),
        "sharpe": sr,
        "sharpe_se": metrics.sharpe_se(sr, len(ret)),
        "sortino": metrics.sortino(x),
        "hit_rate": metrics.hit_rate(x),
        "autocorr": metrics.autocorr_lag1(ret),
    }


# =====================================================================
# GA2 evidence pack E1–E8 (brief §5). `net` = rule net returns, `bench` = benchmark returns,
# `rf` = risk-free; all on the same months (the caller aligns them and prints the window).
# =====================================================================

def _window(s: pd.Series) -> dict:
    return {"start": str(s.index[0]), "end": str(s.index[-1]), "months": len(s)}


def _headline(ret: pd.Series, rf: pd.Series, pos=None) -> dict:
    sr = metrics.sharpe(metrics.excess(ret, rf))
    row = {"cagr": metrics.cagr(ret), "vol": metrics.annual_vol(ret), "sharpe": sr,
           "sharpe_se": metrics.sharpe_se(sr, len(ret)), "mdd": metrics.max_drawdown(ret)}
    if pos is None:     # buy-and-hold benchmark
        row.update({"time_in_market": 1.0, "switches": 0, "turnover_per_year": 0.0})
    else:
        row.update({"time_in_market": backtest.time_in_market(pos), "switches": backtest.n_switches(pos),
                    "turnover_per_year": backtest.turnover_per_year(pos)})
    return row


def e1_headline(net: pd.Series, bench: pd.Series, rf: pd.Series, pos: pd.Series) -> dict:
    """E1: rule and benchmark — CAGR, volatility, Sharpe ± SE, max drawdown, time in market, switches, turnover."""
    return {"window": _window(net), "rule": _headline(net, rf, pos), "benchmark": _headline(bench, rf)}


def e2_sharpe_difference(net, bench, rf, block, draws, seed, level) -> dict:
    """E2: Sharpe(rule) - Sharpe(benchmark) with a paired circular block bootstrap interval; is 0 inside?"""
    return inference.sharpe_diff_interval(net, bench, rf, block, draws, seed, level)


def e3_costs(gross: pd.Series, pos: pd.Series, bench: pd.Series, rf: pd.Series, cost_levels) -> dict:
    """E3: net results for each cost level c, and the break-even cost."""
    rows = []
    for c in cost_levels:
        net = backtest.net_returns(gross, backtest.costs(pos, c))
        rows.append({"c": c, "cagr": metrics.cagr(net), "sharpe": metrics.sharpe(metrics.excess(net, rf)),
                     "advantage_cagr": metrics.cagr(net) - metrics.cagr(bench)})
    be = inference.break_even_cost(gross, bench, backtest.position_changes(pos))
    return {"levels": rows, "break_even_cost": be}


def e4_subperiods(net: pd.Series, bench: pd.Series, rf: pd.Series, starts) -> list:
    """E4: the Sharpe difference from each start date (or sub-window) to the end. Does the sign survive?"""
    out = []
    for s in starts:
        m = net.index >= pd.Period(s, freq="M")
        n, b, f = net[m], bench[m], rf.reindex(net.index)[m]
        d = metrics.sharpe(metrics.excess(n, f)) - metrics.sharpe(metrics.excess(b, f))
        out.append({"start": s, "months": int(m.sum()), "sharpe_diff": d})
    return out


def e5_neighbours(sharpe_by_param: dict) -> dict:
    """E5: Sharpe for the frozen parameter and its neighbours (±1, ±2 steps); plateau or spike."""
    vals = list(sharpe_by_param.values())
    spread = max(vals) - min(vals) if vals else None
    return {"sharpe_by_param": sharpe_by_param, "spread": spread}


def e6_windows(windows: dict, test_opened: list) -> dict:
    """E6: train / validation / test dates and every opening of the test period (DECISIONS.md)."""
    return {"windows": windows, "test_opened": test_opened}


def e7_trials(trials: pd.DataFrame) -> dict:
    """E7: configurations looked at, best and median in-sample Sharpe, expected best Sharpe of that many noise rules."""
    n = len(trials)
    train = pd.to_numeric(trials.loc[trials.get("sample", pd.Series(dtype=str)) == "train", "sharpe"]
                          if n else pd.Series(dtype=float), errors="coerce").dropna()
    best = float(train.max()) if len(train) else None
    median = float(train.median()) if len(train) else None
    sr_std = float(train.std(ddof=1)) if len(train) > 1 else None
    noise = inference.expected_max_sharpe(n, sr_std) if (sr_std is not None and n >= 2) else None
    return {"trials": n, "train_trials": int(len(train)), "best_sharpe": best, "median_sharpe": median,
            "sharpe_std": sr_std, "expected_best_noise_sharpe": noise}


def e8_downside(net: pd.Series, bench: pd.Series, level: float = 0.05) -> dict:
    """E8: worst month and historical 5% VaR for rule and benchmark, with the window."""
    return {"window": _window(net), "level": level,
            "rule": {"worst_month": metrics.worst_month(net), "var": metrics.historical_var(net, level)},
            "benchmark": {"worst_month": metrics.worst_month(bench), "var": metrics.historical_var(bench, level)}}


# =====================================================================
# The Rule Lab / evidence payload (same dict for the API and for evidence/)
# =====================================================================

E_BLOCKS = {
    "E1": "Headline table: CAGR, volatility, Sharpe ± SE, max drawdown, time in market, switches, turnover per year — rule and benchmark",
    "E2": "Sharpe difference rule − benchmark with a paired circular block bootstrap interval; is zero inside?",
    "E3": "Net results for ≥ 3 cost levels c per unit of position change, and the break-even cost",
    "E4": "≥ 3 start dates or sub-windows: does the verdict survive?",
    "E5": "Parameter ± 1 and ± 2 steps: plateau (evidence) or spike (warning)",
    "E6": "Train / validation / test dates; test period opened once, date in DECISIONS.md",
    "E7": "Trial ledger: configurations, best and median in-sample Sharpe, expected best of that many noise rules",
    "E8": "Worst month and historical 5% VaR for rule and benchmark, with the window",
}


def rule_lab(rule_defined: bool, trials: pd.DataFrame, rule_card: dict, result_card: dict,
             windows: dict, test_opened: list, cost_levels: list, computed: dict | None = None) -> dict:
    """
    The whole Rule Lab. While the rule is not defined (RED, team), every E-block says what it will
    contain and why it is empty; E6 and E7 are real already (config and trials.csv).
    `computed` = the E1–E5, E8 results once the rule exists (built by scripts/make_evidence.py).
    """
    blocks = {k: {"title": v, "status": "awaiting_rule"} for k, v in E_BLOCKS.items()}
    blocks["E6"] = {"title": E_BLOCKS["E6"], "status": "ok", **e6_windows(windows, test_opened)}
    blocks["E7"] = {"title": E_BLOCKS["E7"], "status": "ok", **e7_trials(trials)}
    if rule_defined and computed:
        for k, v in computed.items():
            blocks[k] = {"title": E_BLOCKS[k], "status": "ok", **v}
    return {
        "status": "ok" if (rule_defined and computed) else "rule_not_defined",
        "rule_card": rule_card,
        "result_card": result_card,
        "cost_levels": cost_levels,
        "test_locked": not test_opened,
        "evidence": blocks,
    }


def finite(x):
    """NaN/inf -> None, recursively (JSON has no NaN)."""
    if isinstance(x, float):
        return x if math.isfinite(x) else None
    if isinstance(x, dict):
        return {k: finite(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [finite(v) for v in x]
    return x
