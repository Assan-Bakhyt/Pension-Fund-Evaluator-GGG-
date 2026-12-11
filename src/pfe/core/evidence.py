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
# GA2 evidence for the allocation strategy B1 (pfe.core.strategy). The strategy is a set of weights,
# not an in/out switch: "position changes" are the one-way turnover of the transfer months.
# =====================================================================

PORTFOLIOS = ("strategy", "benchmark", "equal", "gmv")


def evaluation_end(windows: dict, test_opened: list):
    """Last month any backtest may use: the end of validation while the test period is closed (E6)."""
    return pd.Period(windows["test" if test_opened else "validation"][1], freq="M")


def strategy_decisions(cfg: dict, end) -> list:
    """Annual decision months whose weights take effect no later than `end`."""
    from pfe.core import strategy as st
    return st.decision_months(cfg["first_decision"], pd.Period(end, freq="M") - 1 - cfg["execution_delay"],
                              cfg["rebalance_every"])


def allocation_row(frame: pd.DataFrame, rf: pd.Series, pi: pd.Series, benchmark: str, decisions: list) -> dict:
    """E1 row of one portfolio: Product Card indicators + share with private managers, transfers, turnover."""
    from pfe.core import strategy as st
    return {**st.summary(frame["gross"], rf, pi), "share_private": st.held_share(frame, benchmark),
            "transfers": sum(d["executed"] for d in decisions), "turnover_per_year": st.turnover_per_year(frame)}


def strategy_evidence(rets: pd.DataFrame, pi: pd.Series, rf: pd.Series, benchmark: str, cfg: dict,
                      windows: dict, test_opened: list, cost_levels: list, boot: dict,
                      subwindows: list | None = None, trial_samples=None) -> dict:
    """
    E1–E5, E8 for the strategy, on the months up to evaluation_end (train + validation while the test is closed),
    plus the trial rows to append to trials.csv (one per configuration and sample). Returns
    {"blocks": {E1: …}, "trials": [...], "runs": {...}} — runs are the month-by-month frames, for the product page.
    `subwindows` [(name, (start, end)), …] replaces the E4 default; `trial_samples` names the windows a trial row is
    written for. Both are only set by the Fresh Series Drill (pfe.core.drill). Defaults: test closed -> E4 = train,
    validation, train+validation and trials for train and validation (the GA2 pack exactly as before); test opened ->
    E4 = train, validation, test, all, and trials also for the test sample.
    """
    from pfe.core import strategy as st
    end = evaluation_end(windows, test_opened)
    ev = rets[rets.index <= end]
    dec = strategy_decisions(cfg, end)
    runs = st.run_portfolios(ev, pi, benchmark, dec, cfg)
    fr = {k: r["frame"] for k, r in runs.items()}
    gross, turnover = fr["strategy"]["gross"], fr["strategy"]["turnover"]
    net, bench = st.net_returns(fr["strategy"], 0.0), fr["benchmark"]["gross"]
    rows = {k: allocation_row(fr[k], rf, pi, benchmark, runs[k]["decisions"]) for k in PORTFOLIOS}

    e1 = {"window": _window(net), "rule": rows["strategy"], "benchmark": rows["benchmark"],
          "others": {"equal": rows["equal"], "gmv": rows["gmv"]},
          "objectives": st.objectives(rows["strategy"], rows["benchmark"]),
          "decisions": runs["strategy"]["decisions"]}
    e2 = e2_sharpe_difference(net, bench, rf, boot["block"], boot["draws"], boot["seed"], boot["level"])
    levels = []
    for c in cost_levels:
        n = st.net_returns(fr["strategy"], c)
        levels.append({"c": c, "vol": metrics.annual_vol(n), "real_cagr": metrics.cagr(metrics.real_returns(n, pi.reindex(n.index))),
                       "cagr": metrics.cagr(n), "sharpe": metrics.sharpe(metrics.excess(n, rf.reindex(n.index))),
                       "advantage_cagr": metrics.cagr(n) - metrics.cagr(bench)})
    e3 = {"levels": levels, "break_even_cost": inference.break_even_cost(gross, bench, turnover)}

    if trial_samples is None:
        trial_samples = ("train", "validation", "test") if test_opened else ("train", "validation")
    subs = subwindows or ([("train", windows["train"]), ("validation", windows["validation"])]
                          + ([("test", windows["test"]), ("all", (windows["train"][0], str(end)))] if test_opened
                             else [("train+validation", (windows["train"][0], str(end)))]))
    e4 = []
    for name, (a, b) in subs:
        m = (net.index >= pd.Period(a, freq="M")) & (net.index <= pd.Period(b, freq="M"))
        if m.sum() < 2:
            continue
        n, bb, f = net[m], bench[m], rf.reindex(net.index)[m]
        e4.append({"window": name, "start": str(n.index[0]), "end": str(n.index[-1]), "months": int(m.sum()),
                   "vol": metrics.annual_vol(n), "vol_benchmark": metrics.annual_vol(bb),
                   "sharpe_diff": metrics.sharpe(metrics.excess(n, f)) - metrics.sharpe(metrics.excess(bb, f))})

    variants, trial_rows = {}, []
    configs = [(lb, cfg["covariance"]) for lb in cfg["lookback_neighbours"]] + [(cfg["lookback"], cfg["covariance_compare"])]
    for lb, cov in configs:
        r = st.simulate(ev, pi, benchmark, dec, "constrained", lb, cfg["min_history"], cov, cfg["execution_delay"], cfg["real_floor"])
        f = r["frame"]
        key = f"L{lb}-{cov}"
        variants[key] = {"lookback": lb, "covariance": cov, **st.summary(f["gross"], rf, pi),
                         "transfers": sum(d["executed"] for d in r["decisions"])}
        for sample in trial_samples:
            a, b = windows[sample]
            g = f["gross"][(f.index >= pd.Period(a, freq="M")) & (f.index <= pd.Period(b, freq="M"))]
            if len(g) < 2:
                continue
            trial_rows.append({"config_id": f"B1-{key}", "rule_version": cfg.get("version", "B1-v1"), "param": lb,
                               "window_start": str(g.index[0]), "window_end": str(g.index[-1]),
                               "sharpe": metrics.sharpe(metrics.excess(g, rf.reindex(g.index))), "cagr": metrics.cagr(g),
                               "mdd": metrics.max_drawdown(g), "sample": sample, "comment": f"covariance={cov}"})
    sharpes = {k: v["sharpe"] for k, v in variants.items() if v["covariance"] == cfg["covariance"]}
    e5 = {**e5_neighbours(sharpes), "variants": variants}
    e8 = e8_downside(net, bench)
    return {"blocks": {"E1": e1, "E2": e2, "E3": e3, "E4": {"windows": e4}, "E5": e5, "E8": e8}, "trials": trial_rows,
            "runs": runs, "window": _window(net)}


# =====================================================================
# The Rule Lab / evidence payload (same dict for the API and for evidence/)
# =====================================================================

E_BLOCKS = {
    "E1": "Headline table: volatility (headline), real CAGR, Sharpe ± SE, Sortino, max drawdown, share with private managers, transfers, turnover per year — strategy vs 100% ENPF/NBK, equal weight and minimum variance",
    "E2": "Sharpe difference rule − benchmark with a paired circular block bootstrap interval; is zero inside?",
    "E3": "Net results for 3 cost levels c per unit of one-way turnover (0%, 0.1%, 0.5%), and the break-even cost",
    "E4": "Sub-windows train, validation (and test, once opened) and all together: does the result survive?",
    "E5": "Look-back 12 / 24 / 36 months and sample covariance instead of Ledoit–Wolf: plateau or spike",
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
