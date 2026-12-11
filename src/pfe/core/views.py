"""
pfe/core/views.py — CORE LAYER: every number shown on the Overview, Risk, Composition and Forecast
screens, as plain JSON-ready dicts. The API (app.py) only calls these; the frontend only renders.

No deposit comparison anywhere (instructor feedback F1): funds compared = ENPF/NBK + the private
managers. The risk-free rate (NBK base rate) is used only inside Sharpe / M².
"""

import pandas as pd

from pfe.core import forecast as fc
from pfe.core import inference, metrics
from pfe.core.evidence import finite


# ---------------------------------------------------------------------
# Windows ending at the latest month (F6)
# ---------------------------------------------------------------------

def monthly_returns(frame: pd.DataFrame, keys, cpi_col: str, rf_col: str) -> dict:
    """{key: monthly returns} for every fund, plus 'rf' and 'pi' (monthly decimals)."""
    out = {k: metrics.returns(frame[k].dropna()) for k in keys}
    out["rf"] = metrics.monthly_rf(frame[rf_col].dropna())
    out["pi"] = metrics.inflation(frame[cpi_col].dropna())
    return out


def window_bounds(rets: dict, benchmark: str, preset_months) -> tuple:
    """(start, end) months: end = latest month with benchmark, rf and CPI; start = `preset_months` returns back."""
    common = rets[benchmark].index.intersection(rets["rf"].index).intersection(rets["pi"].index)
    end = common[-1]
    start = common[0] if preset_months is None else max(common[0], end - (preset_months - 1))
    return start, end


def coverage(rets: dict, keys) -> dict:
    """{key: {first, last, months}} of each fund's monthly returns (None if no data)."""
    out = {}
    for k in keys:
        r = rets.get(k)
        out[k] = None if r is None or len(r) == 0 else {"first": str(r.index[0]), "last": str(r.index[-1]),
                                                         "months": len(r)}
    return out


def common_window(rets: dict, keys, benchmark: str, preset_months) -> dict:
    """
    One window for every selected fund (product v3 §4): the months where the benchmark, the risk-free
    rate, CPI and EVERY selected fund have a return, cut to the trailing preset. Never mixes windows.
    `limited_by` names the selected fund with the latest start when it shortens the window, so the
    screen can offer "drop it to get a longer window".
    """
    base = rets[benchmark].index.intersection(rets["rf"].index).intersection(rets["pi"].index)
    idx = base
    for k in keys:
        if k != benchmark:
            idx = idx.intersection(rets[k].index)
    if len(idx) == 0:
        raise ValueError("the selected funds have no month in common")
    end = idx[-1]

    def start_of(index):
        index = index[index <= end]
        return index[0] if preset_months is None else max(index[0], end - (preset_months - 1))

    start = start_of(idx)
    unrestricted = start_of(base)
    limited_by = None
    if start > unrestricted:
        starts = {k: rets[k].index[0] for k in keys if k != benchmark}
        limited_by = max(starts, key=lambda k: (starts[k], k))
    months = int(((idx >= start) & (idx <= end)).sum())
    return {"start": start, "end": end, "months": months, "limited_by": limited_by,
            "unrestricted_start": str(unrestricted)}


def _window(rets: dict, keys, benchmark: str, preset_months):
    """(start, end, window dict): common window of `keys` if given, else the benchmark window (GA1)."""
    if keys is None:
        start, end = window_bounds(rets, benchmark, preset_months)
        return start, end, None
    w = common_window(rets, keys, benchmark, preset_months)
    return w["start"], w["end"], {**w, "start": str(w["start"]), "end": str(w["end"])}


def _clip(s: pd.Series, start, end) -> pd.Series:
    return s[(s.index >= start) & (s.index <= end)]


def _mode(r: pd.Series, pi: pd.Series, mode: str) -> pd.Series:
    if mode == "real":
        df = pd.concat({"r": r, "pi": pi}, axis=1).dropna()
        return metrics.real_returns(df["r"], df["pi"])
    return r


def _path(r: pd.Series, amount: float) -> list:
    w = metrics.wealth_path(r, amount)
    first = r.index[0] - 1
    return [{"month": str(first), "value": float(amount)}] + [{"month": str(p), "value": float(v)} for p, v in w.items()]


# ---------------------------------------------------------------------
# Screen 1 — Overview (F2, F3)
# ---------------------------------------------------------------------

def m2_table(rets: dict, managers, benchmark: str, start, end, block, draws, seed, level) -> dict:
    """M² alpha vs the benchmark for every manager on its own common months in the window, Holm-adjusted."""
    out = {}
    for k in managers:
        df = pd.concat({"r": rets[k], "b": rets[benchmark], "rf": rets["rf"]}, axis=1).dropna()
        df = _clip(df, start, end)
        if len(df) < 12:
            out[k] = None
            continue
        out[k] = inference.m2_interval(df["r"], df["b"], df["rf"], block, draws, seed, level)
    adj = inference.holm({k: v["p_value"] for k, v in out.items() if v})
    for k, v in out.items():
        if v:
            v["p_holm"] = adj[k]
            v["distinguishable"] = bool(adj[k] < 1 - level)
    return out


def m2_block_sensitivity(rets: dict, managers, benchmark: str, start, end, blocks, draws, seed, level,
                         min_months: int = 24) -> list:
    """
    The Compare screen's M² intervals (m2_table: same window, draws, seed, level, Holm across the same managers)
    recomputed for several bootstrap block lengths. Only managers with ≥ `min_months` own months in the window
    (shorter histories make a 12-month block meaningless). One row per (block, manager).
    """
    def months(k):
        df = pd.concat({"r": rets[k], "b": rets[benchmark], "rf": rets["rf"]}, axis=1).dropna()
        return len(_clip(df, start, end))
    keep = [k for k in managers if months(k) >= min_months]
    rows = []
    for block in blocks:
        table = m2_table(rets, keep, benchmark, start, end, block, draws, seed, level)
        for k in keep:
            v = table[k]
            rows.append({"block": block, "manager": k, "months": months(k), "window_start": str(start),
                         "window_end": str(end), "m2": v["point"], "lo": v["lo"], "hi": v["hi"],
                         "p_value": v["p_value"], "p_holm": v["p_holm"], "distinguishable": v["distinguishable"],
                         "draws": draws, "seed": seed, "level": level})
    return rows


def _real(df: pd.DataFrame, col: str) -> pd.Series:
    return metrics.real_returns(df[col], df["pi"])


def specialists(rets: dict, managers, benchmark: str, start, end) -> dict:
    """
    GA1 metrics for the "For specialists" table (Weeks 3-6), each fund on its own months in the window,
    always NOMINAL and compared with ENPF/NBK on the same months. Benchmark row: no regression vs itself.
    """
    out = {}
    for k in [benchmark] + list(managers):
        df = _clip(pd.concat({"r": rets[k], "b": rets[benchmark], "rf": rets["rf"]}, axis=1).dropna(), start, end)
        if len(df) < 12:
            out[k] = None
            continue
        x = metrics.excess(df["r"], df["rf"])
        sr = metrics.sharpe(x)
        row = {"months": len(df), "first": str(df.index[0]),
               "cagr": metrics.cagr(df["r"]), "vol": metrics.annual_vol(df["r"]),
               "sharpe": sr, "sharpe_se": metrics.sharpe_se(sr, len(df)), "sortino": metrics.sortino(x),
               "mdd": metrics.max_drawdown(df["r"]), "hit_rate": metrics.hit_rate(x),
               "autocorr": metrics.autocorr_lag1(df["r"])}
        if k != benchmark:
            reg = metrics.beta_alpha_r2(x, metrics.excess(df["b"], df["rf"]))
            row.update({"beta": reg["beta"], "beta_lo": reg["ci_low"], "beta_hi": reg["ci_high"], "r2": reg["r2"],
                        "corr": metrics.correlation(df["r"], df["b"]),
                        "te": metrics.tracking_error(df["r"], df["b"]),
                        "ir": metrics.information_ratio(df["r"], df["b"])})
        out[k] = row
    return out


def honesty(rets: dict, manager: str, benchmark: str, start, end) -> dict:
    """
    For the honesty panel: months of the window dropped for the selected manager (no value in one of the
    series), and months after the window end that have unit values but no CPI or base rate yet.
    """
    series = {"manager": rets[manager], "benchmark": rets[benchmark], "rf": rets["rf"], "pi": rets["pi"]}
    _, dropped = metrics.align_window(series, str(start), str(end))
    later = rets[benchmark].index[rets[benchmark].index > end]
    return {"dropped_in_window": dropped, "after_end_waiting_for_macro": [str(p) for p in later]}


def split(frame: pd.DataFrame, manager: str, benchmark: str, preset_months, amount: float, share: float,
          cpi_col: str, rf_col: str, keys=None) -> dict:
    """Move only `share` of the savings to the manager (GA1 Week 8): one-off vs monthly rebalancing."""
    rets = monthly_returns(frame, sorted({benchmark, manager, *(keys or [])}), cpi_col, rf_col)
    start, end, _ = _window(rets, keys, benchmark, preset_months)
    df = _clip(pd.concat({"r": rets[manager], "b": rets[benchmark]}, axis=1).dropna(), start, end)
    sp = metrics.split_transfer(df["r"], df["b"], share, amount)
    return finite({"share": share, "amount": amount,
                   "window": {"start": str(df.index[0]), "end": str(df.index[-1]), "months": len(df)},
                   "all_enpf_kzt": float(metrics.wealth_path(df["b"], amount).iloc[-1]),
                   "all_manager_kzt": float(metrics.wealth_path(df["r"], amount).iloc[-1]),
                   "vol_manager": metrics.annual_vol(df["r"]), "vol_benchmark": metrics.annual_vol(df["b"]),
                   "correlation": metrics.correlation(df["r"], df["b"]), **sp})


def overview(frame: pd.DataFrame, manager, managers, benchmark: str, preset_months, mode: str, amount: float,
             cpi_col: str, rf_col: str, boot: dict, selected=None) -> dict:
    """
    Compare screen. `managers`: the private managers compared (product v3: the ticked ones); `manager`:
    the one the headline numbers are about (None = no private manager ticked). `selected` (ticked keys,
    with the benchmark if ticked) switches on the common window of exactly those funds (v3 §4); None
    keeps the GA1 behaviour (benchmark window, each manager on its own months) used by the annex.
    """
    managers = [k for k in managers if k != benchmark]
    rets = monthly_returns(frame, [benchmark] + managers, cpi_col, rf_col)
    start, end, window = _window(rets, None if selected is None else [benchmark] + managers, benchmark, preset_months)
    shown = [benchmark] + managers if selected is None else [k for k in [benchmark] + managers if k in selected]
    series, annual = {}, {}
    for k in shown:
        r = _mode(_clip(rets[k], start, end), rets["pi"], mode)
        if len(r) == 0:
            continue
        series[k] = {"partial": bool(r.index[0] > start), "first": str(r.index[0]), "path": _path(r, amount)}
        cy = metrics.calendar_year_returns(r)
        annual[k] = [{"year": int(y), "return": float(row["return"]), "months": int(row["months"])}
                     for y, row in cy.iterrows()]

    m2 = m2_table(rets, managers, benchmark, start, end, **boot)
    common = {"as_of": str(end), "window": window or {"start": str(start), "end": str(end)}, "mode": mode,
              "amount": amount, "series": series, "annual": annual, "m2_all": m2,
              "coverage": coverage(rets, [benchmark] + managers),
              "specialists": specialists(rets, managers, benchmark, start, end)}
    if manager is None:
        bp = _clip(pd.concat({"b": rets[benchmark], "pi": rets["pi"]}, axis=1).dropna(), start, end)
        return finite({**common, "kpi": None, "honesty": honesty(rets, benchmark, benchmark, start, end),
                       "prices": _path(bp["pi"] * 0 if mode == "real" else bp["pi"], amount)})
    df = pd.concat({"r": rets[manager], "b": rets[benchmark], "rf": rets["rf"], "pi": rets["pi"]}, axis=1).dropna()
    df = _clip(df, start, end)
    r, b = _mode(df["r"], df["pi"], mode), _mode(df["b"], df["pi"], mode)
    # Real M² (F4): manager, ENPF and the risk-free rate all in today's prices, same months
    real_rf = metrics.real_returns(df["rf"], df["pi"])
    m2_real = metrics.m_squared(_real(df, "r"), _real(df, "b"), real_rf)
    # What the savings needed just to keep up with prices (CPI), same window; flat in real mode
    prices = _path(df["pi"] * 0 if mode == "real" else df["pi"], amount)
    final_m = float(metrics.wealth_path(r, amount).iloc[-1])
    final_b = float(metrics.wealth_path(b, amount).iloc[-1])
    kpi = {
        "window": {"start": str(df.index[0]), "end": str(df.index[-1]), "months": len(df)},
        "cagr": metrics.cagr(r), "cagr_benchmark": metrics.cagr(b),
        "final": final_m, "final_benchmark": final_b,
        "gain": final_m - amount, "gain_vs_benchmark": final_m - final_b,
        "mdd": metrics.max_drawdown(r), "mdd_benchmark": metrics.max_drawdown(b),
        "m2": m2.get(manager), "m2_real": m2_real,
        "prices_final": prices[-1]["value"],
    }
    return finite({**common, "kpi": kpi, "prices": prices, "honesty": honesty(rets, manager, benchmark, start, end)})


# ---------------------------------------------------------------------
# Screen 2 — Risk in plain words (F4)
# ---------------------------------------------------------------------

def _fall(r: pd.Series, amount: float) -> dict:
    w = metrics.wealth_path(r, amount)
    wf = metrics.worst_fall(r)
    peak_value = amount if wf["peak_month"] is None else float(w.loc[wf["peak_month"]])
    bottom_value = float(w.loc[wf["bottom_month"]])
    return {"depth": wf["depth"], "peak_month": None if wf["peak_month"] is None else str(wf["peak_month"]),
            "bottom_month": str(wf["bottom_month"]), "peak_value": peak_value, "bottom_value": bottom_value,
            "loss_kzt": bottom_value - peak_value, "recovery_months": metrics.recovery_months(r)}


def risk(frame: pd.DataFrame, manager: str, benchmark: str, preset_months, amount: float,
         cpi_col: str, rf_col: str, risk_bands, level: float = 0.05, keys=None) -> dict:
    rets = monthly_returns(frame, sorted({benchmark, manager, *(keys or [])}), cpi_col, rf_col)
    start, end, _ = _window(rets, keys, benchmark, preset_months)
    df = _clip(pd.concat({"r": rets[manager], "b": rets[benchmark], "rf": rets["rf"], "pi": rets["pi"]},
                         axis=1).dropna(), start, end)
    out = {"as_of": str(end), "window": {"start": str(df.index[0]), "end": str(df.index[-1]), "months": len(df)},
           "amount": amount, "funds": {}}
    for key, col in ((manager, "r"), (benchmark, "b")):
        r = df[col]
        vol = metrics.annual_vol(r)
        var = metrics.historical_var(r, level)
        out["funds"][key] = {
            "fall": _fall(r, amount),
            "vol": vol, "risk_level": metrics.risk_level(vol, risk_bands),
            "var": var, "var_kzt": var * amount, "cvar": metrics.historical_cvar(r, level),
            "worst_month": metrics.worst_month(r), "worst_month_at": str(r.idxmin()),
            "real_cagr": metrics.cagr(metrics.real_returns(r, df["pi"])),
            "cagr": metrics.cagr(r),
            "sharpe": metrics.sharpe(metrics.excess(r, df["rf"])),
            "rolling_return": [{"month": str(p), "value": float(v)} for p, v in metrics.rolling_return(r).items()],
            "rolling_vol": [{"month": str(p), "value": float(v)} for p, v in metrics.rolling_vol(r).items()],
        }
    m2 = metrics.m_squared(df["r"], df["b"], df["rf"])
    out["m2"] = {"alpha": m2, "sigma_benchmark": metrics.annual_vol(metrics.excess(df["b"], df["rf"])),
                 "manager_return_at_benchmark_risk": m2 + df["b"].mean() * 12,
                 "benchmark_return": df["b"].mean() * 12, "alpha_kzt_per_year": m2 * amount}
    out["var_level"] = level
    out["risk_bands"] = [{"upper": u, "label": l} for u, l in risk_bands]
    return finite(out)


# ---------------------------------------------------------------------
# Screen 3 — Portfolio composition (F7)
# ---------------------------------------------------------------------

def currency_shares(amounts: dict) -> dict:
    """{currency: amount KZT} -> {currency: share of the total}, unrounded. The one formula behind the
    Portfolios page's currency row and the Strategy tab's currency structure."""
    total = sum(amounts.values())
    return {k: x / total for k, x in amounts.items()}


def composition(comp: dict, cmap: dict, labels: dict) -> dict:
    classes = cmap["classes"]
    funds = {}
    for key, v in comp.items():
        if "missing" in v:
            funds[key] = {"label": labels[key], "missing": v["missing"]}
            continue
        as_of = max(v["by_date"])
        amounts = v["by_date"][as_of]["amounts"]
        total = sum(amounts.values())
        by_class = {c["id"]: 0.0 for c in classes}
        for cat, x in amounts.items():
            by_class[cmap["map"][cat]] += x
        ccy = v["currency"]["amounts"]
        ccy_total = sum(ccy.values())
        ccy_share = currency_shares(ccy)
        funds[key] = {
            "label": labels[key], "as_of": as_of, "portfolio": v["by_date"][as_of]["portfolio"],
            "total_kzt": total,
            "classes": [{"id": c["id"], "label": c["label"], "share": by_class[c["id"]] / total} for c in classes],
            "categories": sorted([{"name": cat, "class": cmap["map"][cat], "share": x / total}
                                  for cat, x in amounts.items()], key=lambda d: -d["share"]),
            "currency_as_of": v["currency"]["as_of"],
            "currency": sorted([{"code": k, "share": x} for k, x in ccy_share.items()], key=lambda d: -d["share"]),
            "foreign_share": 1 - ccy_share.get("KZT", 0.0),
            "totals_match": abs(total / ccy_total - 1) < 0.005,
            "files": v["files"], "pull_date": v["pull_date"], "source": v["source"],
        }
    return finite({"classes": classes, "funds": funds})


# ---------------------------------------------------------------------
# Screen 4 — Forecast from today (F5, F6) — SCENARIO
# ---------------------------------------------------------------------

def forecast(frame: pd.DataFrame, manager: str, benchmark: str, cpi_col: str, rf_col: str, inputs: dict, cfg: dict) -> dict:
    rets = monthly_returns(frame, [benchmark, manager], cpi_col, rf_col)
    hist = pd.concat({"r_mgr": rets[manager], "r_enpf": rets[benchmark], "infl": rets["pi"]}, axis=1).dropna()
    res = fc.scenario(inputs["balance"], inputs["salary"], inputs["contribution_rate"], inputs["age"],
                      inputs["retire_age"], inputs["share"], hist, cfg["paths"], cfg["seed"], cfg["block_months"])
    res["inputs"] = inputs
    res["paths"], res["seed"], res["block_months"] = cfg["paths"], cfg["seed"], cfg["block_months"]
    return finite(res)


# ---------------------------------------------------------------------
# Screen — Pension mix (product v3 §5) — HYPOTHETICAL, not GA2 evidence
# ---------------------------------------------------------------------

def mix(frame: pd.DataFrame, weights_pct: dict, keys, benchmark: str, preset_months, amount: float,
        cpi_col: str, rf_col: str, boot: dict, rebalance: str = "none", locked=frozenset(),
        available=None, example: dict | None = None) -> dict:
    """
    The saver's mix on the common window of the ticked funds and every fund with a weight (§4, §5.2).
    `weights_pct`: {private manager: % of savings} as typed by the saver; ENPF/NBK gets the remainder. `available`: ticked funds that can
    receive savings (for the presets); `example`: the team's example preset, offered only if all of it is available.
    """
    from pfe.core import mix as mx
    w = mx.full_weights(mx.from_percent(weights_pct), benchmark, locked)
    funds = list(dict.fromkeys([benchmark, *(keys or []), *w]))
    rets = monthly_returns(frame, funds, cpi_col, rf_col)
    win = common_window(rets, funds, benchmark, preset_months)
    start, end = win["start"], win["end"]
    held = [k for k in funds if w.get(k, 0) > 0] or [benchmark]
    if benchmark not in held:
        held = [benchmark] + held
    df = _clip(pd.concat({k: rets[k] for k in held} | {"rf": rets["rf"], "pi": rets["pi"]}, axis=1).dropna(), start, end)
    if len(df) < 2:
        raise ValueError("too few common months for a mix")
    res = mx.evaluate(df[held], df["rf"], df["pi"], {k: w.get(k, 0.0) for k in held}, benchmark, amount, rebalance, boot)
    r = res.pop("returns")
    avail = [k for k in (available or []) if k not in locked]
    presets = {"all_benchmark": {}, "equal": mx.to_percent(mx.equal_split(avail, benchmark))}
    if example and all(k in avail for k in example):
        presets["example"] = mx.to_percent(example)
    return finite({
        **res,
        "weights": w, "weights_pct": mx.to_percent(w), "remainder": w[benchmark],
        "remainder_pct": mx.to_percent(w)[benchmark], "amount": amount, "as_of": str(end),
        "component_paths": {k: _path(df[k], amount) for k in held},
        "window": {**win, "start": str(start), "end": str(end)},
        "path": _path(r, amount), "path_real": _path(metrics.real_returns(r, df["pi"]), amount),
        "presets": presets, "hypothetical": True,
    })


# ---------------------------------------------------------------------
# Screen — Strategy (B1): today's recommended split and how the rule did on past months
# ---------------------------------------------------------------------

def strategy_inputs(frame: pd.DataFrame, funds: list, cpi_col: str, rf_col: str, start) -> tuple:
    """(returns: months × funds, inflation, risk-free) from `start` on, on the months where the benchmark
    (funds[0]), CPI and the risk-free rate all exist."""
    rets = pd.DataFrame({k: metrics.returns(frame[k].dropna()) for k in funds})
    pi = metrics.inflation(frame[cpi_col].dropna())
    rf = metrics.monthly_rf(frame[rf_col].dropna())
    keep = rets[funds[0]].notna() & rets.index.isin(pi.index) & rets.index.isin(rf.index) \
        & (rets.index >= pd.Period(start, freq="M"))
    return rets.loc[keep], pi, rf


def strategy_today(rets: pd.DataFrame, pi: pd.Series, benchmark: str, allowed, cfg: dict, amount: float) -> dict:
    """
    The decision the rule makes now, from the latest `lookback` months, over the funds this saver may hold.
    No feasible split -> Do Nothing (everything stays with the benchmark).
    """
    from pfe.core import strategy as st
    t = rets.index[-1]
    with_data = st.eligible(rets, t, cfg["lookback"], cfg["min_history"])
    keys = [k for k in rets.columns if k in with_data and (k == benchmark or k in allowed)]
    window = rets.loc[rets.index <= t, keys].tail(cfg["lookback"])
    d = st.target_weights(window, pi, "constrained", cfg["covariance"], cfg["real_floor"])
    w = d["weights"] if d["feasible"] else {benchmark: 1.0}
    vec = [w.get(k, 0.0) for k in keys]
    mu = d["mu_real"]
    b = keys.index(benchmark)
    excluded = [{"key": k, "reason": "not_allowed" if (k != benchmark and k not in allowed) else "short_history"}
                for k in rets.columns if k not in keys]
    order = sorted(keys, key=lambda k: -w.get(k, 0.0))
    return finite({
        "as_of": str(t), "window": {"start": str(window.index[0]), "end": str(window.index[-1]), "months": len(window)},
        "feasible": d["feasible"], "fallback": not d["feasible"], "funds": order, "excluded": excluded,
        "weights": {k: w.get(k, 0.0) for k in order},
        "weights_pct": {k: round(w.get(k, 0.0) * 100, 1) for k in order},
        "kzt": {k: amount * w.get(k, 0.0) for k in order},
        "vol": st.portfolio_vol(vec, d["cov"]), "vol_benchmark": st.portfolio_vol([float(i == b) for i in range(len(keys))], d["cov"]),
        "real_return": (1 + sum(mu[k] * w.get(k, 0.0) for k in keys)) ** 12 - 1,
        "real_return_benchmark": (1 + mu[benchmark]) ** 12 - 1,
        "real_return_by_fund": {k: (1 + mu[k]) ** 12 - 1 for k in order},
        "shrinkage": d["shrinkage"], "amount": amount,
    })


def strategy_backtest(evidence_pack: dict, rf: pd.Series, pi: pd.Series, amount: float, test_locked: bool) -> dict:
    """The strategy and its benchmarks on the evaluation months, in tenge (same runs as the evidence pack E1)."""
    from pfe.core import strategy as st
    runs = evidence_pack["runs"]
    out = {}
    for name, r in runs.items():
        g = r["frame"]["gross"]
        out[name] = {**st.summary(g, rf, pi, amount), "path": _path(g, amount),
                     "path_real": _path(metrics.real_returns(g, pi.reindex(g.index)), amount)}
    e1 = evidence_pack["blocks"]["E1"]
    return finite({"window": evidence_pack["window"], "test_locked": test_locked, "portfolios": out,
                   "objectives": e1["objectives"], "decisions": e1["decisions"],
                   "sharpe_diff": evidence_pack["blocks"]["E2"]})
