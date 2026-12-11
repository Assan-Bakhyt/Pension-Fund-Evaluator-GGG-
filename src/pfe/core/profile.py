"""Personalized Strategy — the sixth Advisor mode, "personal" (queue 1 of docs/brief/PFE_TZ_Personalized_Strategy.md,
part 4; DECISIONS #58). Pure functions.

What is new here: the client's risk profile (human capital ratio HCR, risk capacity RC, risk tolerance RT, glide path
c(H), risk share s), the target volatility σ_target on the σ_min … σ_maxret scale, the recovery filter and the
decision table. Everything else is reused from pfe.core.advisor (funds, Ledoit–Wolf estimates, 5-point grid, stress
matrix, portfolio metrics), so the five existing objectives and B1 are untouched. Method: docs/METHODS.md §P.
"""

from types import SimpleNamespace

import numpy as np
import pandas as pd

from pfe.core import advisor
from pfe.core.advisor import FUNDS, PRIVATE

DECISIONS = ("PAYOUT", "DATA_MISSING", "INFEASIBLE", "KEEP_ENPF", "TRANSFER_CAUTION", "TRANSFER")
FILTERS = ("real_floor", "loss_limit", "recovery")
RT_SCORES = (0.0, 0.5, 1.0)
TOL = 1e-12
UNITS = 20                                   # 5-point steps of the whole portfolio

# Every portfolio of the five funds on a 5-point grid (NBK first, Σw = 1, w ≥ 0): 10 626 rows
FULL_GRID = np.array([
    (a, b, c, d, UNITS - a - b - c - d)
    for a in range(UNITS + 1)
    for b in range(UNITS + 1 - a)
    for c in range(UNITS + 1 - a - b)
    for d in range(UNITS + 1 - a - b - c)
]) / UNITS


# ---------------------------------------------------------------------------------------- profile

def years_to_retirement(age, sex, rule):
    """H in whole years and months until the savings return to NBK. Sex not given (#71 of the brief): both
    retirement ages are computed and the smaller H is used, so the profile is never riskier than either."""
    ages = [int(rule["male"]), int(rule["female"])] if sex not in ("male", "female") else [int(rule[sex])]
    retire_age = min(ages)
    years = retire_age - age
    return {"retire_age": retire_age, "years": years, "months": years * 12, "sex_assumed": sex not in ("male", "female")}


def contribution_summary(mode, value, employed, cap, cap_verified, rate):
    """Monthly OPV C used for the future contributions. mode "opv": the amount typed; "salary": rate × salary.
    Not employed -> C = 0. Above the legal maximum `cap`: while the cap fact is unverified it is a model assumption,
    so C is capped with a warning; once verified the request is refused (ValueError "opv_cap").
    Contributions stay constant in today's prices until retirement (real growth 0, brief #59)."""
    if value is None or value < 0:
        raise ValueError("contribution")
    raw = 0.0 if not employed else (value * rate if mode == "salary" else float(value))
    over = cap is not None and raw > cap + TOL
    if over and cap_verified:
        raise ValueError("opv_cap")
    monthly = min(raw, cap) if over else raw
    return {"mode": mode, "employed": bool(employed), "typed": float(value), "raw": raw, "monthly": monthly,
            "annual": 12 * monthly, "cap": cap, "capped": over, "cap_verified": bool(cap_verified),
            "real_growth": 0.0}


def human_capital(savings, contribution, years, rate, haircut):
    """PV_C = k·C·(1 − (1+r)^−H)/r, C = annual OPV (12 × monthly, constant in real terms), r real; HCR = PV_C/(S+PV_C).
    Edge cases: H ≤ 0 -> PAYOUT; C = 0, S > 0 -> HCR 0; S = 0, PV_C > 0 -> HCR 1; both 0 -> DATA_MISSING."""
    if savings < 0 or contribution < 0:
        raise ValueError("negative input")
    if years <= 0:
        return {"pv_c": 0.0, "hcr": None, "status": "PAYOUT"}
    annual = 12 * contribution
    factor = years if rate == 0 else (1 - (1 + rate) ** -years) / rate
    pv = haircut * annual * factor
    if savings == 0 and pv == 0:
        return {"pv_c": 0.0, "hcr": None, "status": "DATA_MISSING"}
    return {"pv_c": pv, "hcr": pv / (savings + pv), "status": "OK"}


def risk_tolerance(answers):
    """RT = mean of the three answers scored 0 / 0.5 / 1 (brief #60). None if any answer is missing."""
    if answers is None or len(answers) != 3 or any(a is None for a in answers):
        return None
    if any(float(a) not in RT_SCORES for a in answers):
        raise ValueError("rt_answers")
    return float(np.mean([float(a) for a in answers]))


def glide(years, nodes):
    """c(H): linear between the nodes (H, c); flat below the first node and above the last (np.interp)."""
    hs, cs = zip(*nodes)
    return float(np.interp(years, hs, cs))


def risk_profile(savings, contribution, years, answers, p):
    """s = min(RC, RT, c(H)): position on the σ_min … σ_maxret scale (not the share of money with private managers).
    `limited_by` lists every term equal to the minimum (rc | rt | glide)."""
    hc = human_capital(savings, contribution, years, p["real_rate"], p["income_haircut"])
    out = {"years": years, "pv_c": hc["pv_c"], "hcr": hc["hcr"], "status": hc["status"],
           "saved_share": None, "rc": None, "rt": risk_tolerance(answers), "glide": None, "s": None,
           "limited_by": []}
    if hc["status"] != "OK":
        return out
    out["saved_share"] = 1 - hc["hcr"]            # the bar "future contributions HCR / already saved 1 − HCR"
    out["rc"] = p["rc_floor"] + p["rc_slope"] * hc["hcr"]
    out["glide"] = glide(years, p["glide_nodes"])
    if out["rt"] is None:
        return out
    terms = {"rc": out["rc"], "rt": out["rt"], "glide": out["glide"]}
    out["s"] = min(terms.values())
    out["limited_by"] = [k for k, v in terms.items() if v <= out["s"] + TOL]
    return out


# ---------------------------------------------------------------------------------------- grids

def base_grid(allowed, cap):
    """All structurally admissible portfolios: 5-point grid of the whole portfolio, no weight on a manager the
    client cannot transfer to, each private manager ≤ cap. Before the NBK mode and before any filter."""
    mask = np.asarray(allowed, dtype=bool)
    priv = FULL_GRID[:, 1:]
    keep = (priv[:, ~mask] == 0).all(axis=1) & (priv <= cap + TOL).all(axis=1)
    return FULL_GRID[keep]


def selection_grid(allowed, cap, nbrk=None):
    """Portfolios matching the client's NBK mode. nbrk None = auto (the base grid). Manual: NBK share a fixed,
    the private part on its own 5-point grid w_i = (1 − a)·q_i (advisor.GRID), each private manager ≤ cap.
    Returns (weights, reason): reason "no_manager" or "private_cap" when no portfolio exists."""
    if nbrk is None:
        return base_grid(allowed, cap), None
    a = nbrk / 100
    if a >= 1:
        return np.array([[1.0] + [0.0] * len(PRIVATE)]), None
    rows, mask = advisor._private_rows(allowed)
    if not mask.any():
        return np.zeros((0, len(FUNDS))), "no_manager"
    w = np.column_stack((np.full(len(rows), a), (1 - a) * rows))
    w = w[(w[:, 1:] <= cap + TOL).all(axis=1)]
    return w, (None if len(w) else "private_cap")


# ---------------------------------------------------------------------------------------- recovery

def drawdown_months(returns):
    """Drawdown episodes of each column of monthly returns (T × m), V_0 = 100, V_t = V_{t−1}(1 + R_t).
    An episode runs from the previous peak to the month the peak is regained. Returns months:
    completed (longest finished episode), current (age of the open drawdown at the end; right-censored),
    and the deepest drawdown."""
    r = np.asarray(returns, dtype=float)
    t, m = r.shape
    v = 100 * np.vstack((np.ones((1, m)), np.cumprod(1 + r, axis=0)))
    peak = np.maximum.accumulate(v, axis=0)
    under = v < peak * (1 - TOL)
    idx = np.arange(t + 1)[:, None]
    last_peak = np.maximum.accumulate(np.where(under, 0, idx), axis=0)
    recovered = under[:-1] & ~under[1:]
    completed = np.where(recovered, idx[1:] - last_peak[:-1], 0).max(axis=0, initial=0)
    current = np.where(under[-1], t - last_peak[-1], 0)
    return completed.astype(int), current.astype(int), (v / peak - 1).min(axis=0)


def _trailing_run(valid):
    """Start and end positions of the last run of consecutive True values (None if there is none)."""
    pos = np.flatnonzero(valid)
    if not len(pos):
        return None
    end = start = pos[-1]
    while start > 0 and valid[start - 1]:
        start -= 1
    return start, end


def recovery(weights, returns, months_available):
    """Recovery filter (personal only): each portfolio with constant weights over the longest unbroken common
    history of the funds it holds. D_obs = max(D_completed, D_current); pass when D_obs < M_available."""
    w = np.asarray(weights, dtype=float)
    returns = returns[list(FUNDS)]
    returns = returns.reindex(pd.period_range(returns.index[0], returns.index[-1], freq="M"))
    n = len(w)
    out = {k: np.zeros(n, dtype=int) for k in ("completed", "current", "observed", "months")}
    out["depth"] = np.zeros(n)
    out["start"] = np.array([None] * n, dtype=object)
    out["end"] = np.array([None] * n, dtype=object)
    held = w > TOL
    patterns, groups = np.unique(held, axis=0, return_inverse=True)
    for g, pattern in enumerate(patterns):
        rows = np.flatnonzero(groups.ravel() == g)
        sub = returns.loc[:, pattern]
        run = _trailing_run(sub.notna().all(axis=1).to_numpy())
        if run is None:
            out["observed"][rows] = np.iinfo(int).max     # no history: cannot pass
            continue
        hist = sub.iloc[run[0]:run[1] + 1]
        port = hist.to_numpy() @ w[rows][:, pattern].T
        done, cur, depth = drawdown_months(port)
        out["completed"][rows], out["current"][rows], out["depth"][rows] = done, cur, depth
        out["observed"][rows] = np.maximum(done, cur)
        out["months"][rows] = len(hist)
        out["start"][rows], out["end"][rows] = str(hist.index[0]), str(hist.index[-1])
    out["pass"] = out["observed"] < months_available
    return out


def _recovery_row(rec, i, months_available):
    return {"completed": int(rec["completed"][i]), "current": int(rec["current"][i]),
            "observed": int(rec["observed"][i]), "months": int(rec["months"][i]), "depth": float(rec["depth"][i]),
            "start": rec["start"][i], "end": rec["end"][i], "months_available": months_available,
            "pass": bool(rec["pass"][i])}


# ---------------------------------------------------------------------------------------- selection

def _stats(estimates, shocks, w):
    annual, cov, _, mu_real, _ = estimates
    return {"mu": w @ (annual / 12), "sigma": np.sqrt(np.maximum(np.einsum("ij,jk,ik->i", w, cov, w), 0)),
            "real": w @ mu_real, "worst": (w @ shocks.T).min(axis=1), "hhi": (w ** 2).sum(axis=1)}


def _best(st, ok):
    """Max expected return among `ok`; ties (#64 of the brief): lower volatility -> smaller stress loss ->
    lower HHI -> first grid point in FUNDS order. None if nothing is ok."""
    idx = np.flatnonzero(ok)
    if not len(idx):
        return None
    r = lambda x: np.round(x[idx], 12)  # noqa: E731 — equal up to floating noise counts as a tie
    order = np.lexsort((idx, r(st["hhi"]), r(-st["worst"]), r(st["sigma"]), r(-st["mu"])))
    return int(idx[order[0]])


def _filters(st, rec, limit, real_applies):
    real_ok = st["real"] >= -TOL if real_applies else np.ones(len(st["real"]), dtype=bool)
    limit_ok = np.ones(len(st["real"]), dtype=bool) if limit is None else st["worst"] >= -limit / 100 - TOL
    return {"real_floor": real_ok, "loss_limit": limit_ok, "recovery": rec["pass"]}


def _report(estimates, shocks, usd, w, amount):
    m = advisor.portfolio_metrics(estimates, shocks, usd, w)
    mu = float(np.asarray(w) @ (estimates[0] / 12))
    return {**m, "expected_return": (1 + mu) ** 12 - 1, "mu_monthly": mu,
            "hhi": float(np.square(w).sum()), "amounts": (np.asarray(w) * amount).tolist(),
            "loss": amount * max(-m["worst"], 0)}


def _filter_rows(i, st, ok, rec, limit, real_applies, months_available, amount):
    return {
        "real_floor": {"applied": real_applies, "pass": bool(ok["real_floor"][i]), "value": float(st["real"][i]),
                       "annual": (1 + float(st["real"][i])) ** 12 - 1},
        "loss_limit": {"applied": limit is not None, "pass": bool(ok["loss_limit"][i]), "limit": limit,
                       "worst": float(st["worst"][i]), "loss": amount * max(-float(st["worst"][i]), 0)},
        "recovery": _recovery_row(rec, i, months_available),
    }


def personal(estimates, shocks, usd, returns, inp, p, allowed, today, unverified=()):
    """Personalized Strategy. `inp`: savings S, contribution (summary from contribution_summary), years H,
    months_left, answers (3), limit L (% or None), nbrk (% or None = auto), current (weights or None).
    `allowed`: private managers the client may transfer to (eligibility). `unverified`: legal facts the result
    relies on that are not verified (decision rule 8). `today`: calculation month (YYYY-MM)."""
    amount = float(inp.savings)
    c_month = inp.contribution["monthly"]
    prof = risk_profile(amount, c_month, inp.years, inp.answers, p)
    head = {"objective": "personal", "funds": list(FUNDS), "contribution_summary": inp.contribution,
            "risk_profile": prof, "nbrk_mode": "auto" if inp.nbrk is None else "manual", "nbrk": inp.nbrk,
            "limit": inp.limit, "private_cap": p["private_cap"], "months_to_retirement": inp.months_left,
            "glide_nodes": p["glide_nodes"], "assumptions": {k: p[k] for k in (
                "real_rate", "income_haircut", "rc_floor", "rc_slope", "hcr_keep", "h_keep",
                "auto_return_buffer_months", "real_filter_min_months", "benchmark_margin")},
            "limit_examples": [{"limit": lim, "loss": amount * lim / 100, "after": amount * (1 - lim / 100)}
                               for lim in advisor.LIMITS if lim is not None]}
    if prof["status"] in ("PAYOUT", "DATA_MISSING"):
        return {**head, "status": prof["status"], "action": "DO_NOTHING", "breach": [],
                "investment_decision": prof["status"], "decision_rule": 1 if prof["status"] == "PAYOUT" else 2}
    if prof["s"] is None:                    # risk questions not answered yet: profile numbers only
        return {**head, "status": None, "action": None, "breach": [], "investment_decision": None,
                "decision_rule": None}

    cap = p["private_cap"]
    base = base_grid(allowed, cap)
    bst = _stats(estimates, shocks, base)
    i_min = int(np.argmin(np.round(bst["sigma"], 12)))      # lowest volatility; ties: first grid point
    i_max = _best(bst, np.ones(len(base), dtype=bool))
    s_min, s_max = float(bst["sigma"][i_min]), float(bst["sigma"][i_max])
    s_target = s_min + prof["s"] * (s_max - s_min)
    target = {"sigma_min": s_min, "sigma_maxret": s_max, "sigma_target": s_target,
              "min_weights": base[i_min].tolist(), "maxret_weights": base[i_max].tolist(),
              "base_candidates": len(base)}

    grid, empty = selection_grid(allowed, cap, inp.nbrk)
    nb = np.array([[1.0] + [0.0] * len(PRIVATE)])
    months_available = inp.months_left - p["auto_return_buffer_months"]
    real_applies = min(advisor.HISTORY_MONTHS, inp.months_left) >= p["real_filter_min_months"]
    nb_st = _stats(estimates, shocks, nb)
    nb_rec = recovery(nb, returns, months_available)
    nb_ok = _filters(nb_st, nb_rec, inp.limit, real_applies)
    nb_pass = all(bool(nb_ok[f][0]) for f in FILTERS)
    nbrk_check = {**_report(estimates, shocks, usd, nb[0], amount),
                  "filters": _filter_rows(0, nb_st, nb_ok, nb_rec, inp.limit, real_applies, months_available, amount),
                  "pass": nb_pass, "within_target": bool(nb_st["sigma"][0] <= s_target + TOL)}
    common = {**head, "target_volatility": target, "nbrk_check": nbrk_check, "candidates": len(grid),
              "real_filter_applied": real_applies, "months_available": months_available,
              "schedule": schedule(inp.years, p["glide_nodes"], today)}

    if not len(grid):
        return {**common, **_infeasible([empty]), "filter_counts": None, "no_filter": None}
    st = _stats(estimates, shocks, grid)
    rec = recovery(grid, returns, months_available)
    ok = _filters(st, rec, inp.limit, real_applies)
    risk_ok = st["sigma"] <= s_target + TOL
    passed = risk_ok & ok["real_floor"] & ok["loss_limit"] & ok["recovery"]
    counts = {"risk_target": int(risk_ok.sum()), **{f: int(ok[f].sum()) for f in FILTERS}, "all": int(passed.sum())}
    j = _best(st, risk_ok)                   # the same target without the filters
    no_filter = None if j is None else {**_report(estimates, shocks, usd, grid[j], amount),
                                        "filters": _filter_rows(j, st, ok, rec, inp.limit, real_applies,
                                                                months_available, amount)}
    common.update(filter_counts=counts, no_filter=no_filter)
    i = _best(st, passed)
    if i is None:
        breach = [f for f, mask in (("risk_target", risk_ok), *((f, ok[f]) for f in FILTERS)) if not mask.any()]
        return {**common, **_infeasible(breach or ["combined"])}

    chosen = _report(estimates, shocks, usd, grid[i], amount)
    filters = _filter_rows(i, st, ok, rec, inp.limit, real_applies, months_available, amount)
    delta = chosen["mu_monthly"] - nbrk_check["mu_monthly"]
    rule, decision, reasons = decide(prof, inp.years, p, nb_pass, nbrk_check["filters"], 12 * delta,
                                     filters["recovery"]["current"] > 0, unverified)
    target_w = nb[0] if decision == "KEEP_ENPF" else grid[i]
    rebalance = None
    if inp.current is not None:
        to = 0.5 * float(np.abs(target_w - np.asarray(inp.current, dtype=float)).sum())
        rebalance = {"current": list(inp.current), "turnover": to, "amount": to * amount}
    action = "DO_NOTHING" if rebalance is not None and rebalance["turnover"] < 1e-9 else "TRANSFER"
    return {**common, "status": "FEASIBLE", "action": action, "breach": [],
            "investment_decision": decision, "decision_rule": rule, "decision_reasons": reasons,
            "delta_mu": delta, "delta_expected": chosen["expected_return"] - nbrk_check["expected_return"],
            "selected": chosen, "filter_results": filters,
            "weights": target_w.tolist(), "amounts": (target_w * amount).tolist(),
            "rebalance": rebalance,
            "recovery_results": {"portfolio": filters["recovery"],
                                 "funds": fund_recovery(returns, months_available)}}


def _infeasible(breach):
    return {"status": "INFEASIBLE", "action": "DO_NOTHING", "breach": breach, "investment_decision": "INFEASIBLE",
            "decision_rule": 3, "decision_reasons": breach, "weights": None, "amounts": None, "selected": None,
            "filter_results": None, "rebalance": None, "delta_mu": None, "delta_expected": None,
            "recovery_results": None}


def decide(prof, years, p, nbrk_pass, nbrk_filters, delta, open_drawdown, unverified):
    """Decision table of the brief (4.7), first matching rule; rules 1–3 are handled before (PAYOUT,
    DATA_MISSING, INFEASIBLE). `delta`: annual arithmetic Δμ = 12·(μ_strategy − μ_NBK), compared with
    benchmark_margin (annual, decimal). Returns (rule number, investment_decision, reasons)."""
    if prof["hcr"] <= p["hcr_keep"] + TOL and years <= p["h_keep"] and nbrk_pass:
        return 4, "KEEP_ENPF", ["almost_saved"]
    if nbrk_pass and delta <= p["benchmark_margin"] + TOL:
        return 6, "KEEP_ENPF", ["nbrk_not_worse"]
    if not nbrk_pass:
        return 7, "TRANSFER_CAUTION", ["nbrk_failed:" + f for f in FILTERS if not nbrk_filters[f]["pass"]]
    reasons = (["open_drawdown"] if open_drawdown else []) + ["unverified:" + f for f in unverified]
    if reasons:
        return 8, "TRANSFER_CAUTION", reasons
    return 9, "TRANSFER", []


def fund_recovery(returns, months_available):
    """Recovery of each fund alone (information only, not a filter)."""
    eye = np.eye(len(FUNDS))
    rec = recovery(eye, returns, months_available)
    return [{"key": k, **_recovery_row(rec, i, months_available)} for i, k in enumerate(FUNDS)]


def schedule(years, nodes, today):
    """Next annual review (12 months after the calculation month) and the next glide-path node the client
    will cross (years before retirement), when c(H) starts to fall faster or slower."""
    review = str(pd.Period(today, freq="M") + 12)
    below = [n for n in nodes if n[0] < years]
    nxt = max(below, key=lambda n: n[0]) if below else None
    return {"next_review": review,
            "next_glide_node": None if nxt is None else {"years": nxt[0], "in_years": years - nxt[0], "c": nxt[1]}}


def inputs(**kw):
    """The personal inputs as one object (attribute access, like the API model)."""
    return SimpleNamespace(**kw)
