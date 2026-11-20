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
          cpi_col: str, rf_col: str) -> dict:
    """Move only `share` of the savings to the manager (GA1 Week 8): one-off vs monthly rebalancing."""
    rets = monthly_returns(frame, [benchmark, manager], cpi_col, rf_col)
    start, end = window_bounds(rets, benchmark, preset_months)
    df = _clip(pd.concat({"r": rets[manager], "b": rets[benchmark]}, axis=1).dropna(), start, end)
    sp = metrics.split_transfer(df["r"], df["b"], share, amount)
    return finite({"share": share, "amount": amount,
                   "window": {"start": str(df.index[0]), "end": str(df.index[-1]), "months": len(df)},
                   "all_enpf_kzt": float(metrics.wealth_path(df["b"], amount).iloc[-1]),
                   "all_manager_kzt": float(metrics.wealth_path(df["r"], amount).iloc[-1]),
                   "vol_manager": metrics.annual_vol(df["r"]), "vol_benchmark": metrics.annual_vol(df["b"]),
                   "correlation": metrics.correlation(df["r"], df["b"]), **sp})


def overview(frame: pd.DataFrame, manager: str, managers, benchmark: str, preset_months, mode: str, amount: float,
             cpi_col: str, rf_col: str, boot: dict) -> dict:
    rets = monthly_returns(frame, [benchmark] + list(managers), cpi_col, rf_col)
    start, end = window_bounds(rets, benchmark, preset_months)
    series, annual = {}, {}
    for k in [benchmark] + list(managers):
        r = _mode(_clip(rets[k], start, end), rets["pi"], mode)
        if len(r) == 0:
            continue
        series[k] = {"partial": bool(r.index[0] > start), "first": str(r.index[0]), "path": _path(r, amount)}
        cy = metrics.calendar_year_returns(r)
        annual[k] = [{"year": int(y), "return": float(row["return"]), "months": int(row["months"])}
                     for y, row in cy.iterrows()]

    df = pd.concat({"r": rets[manager], "b": rets[benchmark], "rf": rets["rf"], "pi": rets["pi"]}, axis=1).dropna()
    df = _clip(df, start, end)
    r, b = _mode(df["r"], df["pi"], mode), _mode(df["b"], df["pi"], mode)
    m2 = m2_table(rets, managers, benchmark, start, end, **boot)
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
    return finite({"as_of": str(end), "window": {"start": str(start), "end": str(end)}, "mode": mode,
                   "amount": amount, "series": series, "annual": annual, "kpi": kpi, "m2_all": m2, "prices": prices,
                   "specialists": specialists(rets, managers, benchmark, start, end),
                   "honesty": honesty(rets, manager, benchmark, start, end)})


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
         cpi_col: str, rf_col: str, risk_bands, level: float = 0.05) -> dict:
    rets = monthly_returns(frame, [benchmark, manager], cpi_col, rf_col)
    start, end = window_bounds(rets, benchmark, preset_months)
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
        funds[key] = {
            "label": labels[key], "as_of": as_of, "portfolio": v["by_date"][as_of]["portfolio"],
            "total_kzt": total,
            "classes": [{"id": c["id"], "label": c["label"], "share": by_class[c["id"]] / total} for c in classes],
            "categories": sorted([{"name": cat, "class": cmap["map"][cat], "share": x / total}
                                  for cat, x in amounts.items()], key=lambda d: -d["share"]),
            "currency_as_of": v["currency"]["as_of"],
            "currency": sorted([{"code": k, "share": x / ccy_total} for k, x in ccy.items()], key=lambda d: -d["share"]),
            "foreign_share": 1 - ccy.get("KZT", 0.0) / ccy_total,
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
