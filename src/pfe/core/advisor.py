"""Portfolio selection and cash-flow projection for Pension Advisor 2.0 (the "Strategy" tab).

Rules: RULE_CARD_ADVISOR.md (B1 — Updated Rule Card, docs/brief/B1_Updated_Rule_Card.pdf). The original B1
research rule (RULE_CARD.md, pfe.core.strategy) is kept for comparison; its Ledoit–Wolf estimator and historical
real mean are reused here unchanged.

Pure functions. Returns, covariance and USD shares come from the official ENPF snapshot (data/raw/);
the three expert stress shocks are scenario assumptions (config/advisor_demo.json). Method: docs/METHODS.md §A.
"""

from itertools import product

import numpy as np
import pandas as pd

from pfe.core.strategy import ledoit_wolf_cc, real_mean, sample_cov
from pfe.core.views import currency_shares

# The rule card's universe (R2) and the funds its stress table covers (R7): set by the team, not by the register.
# The register is checked against it on every calculation (outside_universe): a register manager that is open
# and has 24 months of returns but is not listed here is reported, so the team can extend R2/R7.
FUNDS = ("NBRK", "HF", "CENTRAS", "BCC", "ALATAU")
PRIVATE = FUNDS[1:]
OBJECTIVES = ("return", "variance", "parity", "maximin", "equal")
LIMITS = (0, 5, 10, 20, None)
STRESSES = ("private_down", "nbrk_down", "market_crisis", "fx_down")
HISTORY_MONTHS = 24
# Private weights q inside the private part, 5-point steps, every q >= 0 and sum(q) = 1
GRID = np.array([
    (a, b, c, 20 - a - b - c)
    for a in range(21)
    for b in range(21 - a)
    for c in range(21 - a - b)
]) / 20


class DataGap(ValueError):
    """A series a required calculation needs is missing: status DATA_MISSING ("not enough data"), never INFEASIBLE.
    `series`: returns | cpi | usd_kzt | currency | currency_date; `missing`: the months, funds or dates concerned."""

    def __init__(self, series, missing, message):
        super().__init__(message)
        self.series, self.missing = series, [str(m) for m in missing]


# ---------------------------------------------------------------------------------------- inputs

def outside_universe(candidates, returns_count, funds=FUNDS, months=HISTORY_MONTHS):
    """Register managers open to new transfers (`candidates`) that the rule card's universe leaves out, with their
    number of monthly returns. `ready` = enough history for the optimisation: the rule card (R2 universe, R7 stress
    table) must then be extended by the team — the calculator never adds a fund without its expert shocks."""
    return [{"key": k, "months": int(returns_count.get(k, 0)), "ready": int(returns_count.get(k, 0)) >= months}
            for k in candidates if k not in funds]


def latest_return_month(frame, funds=FUNDS):
    """Last month with a month-end unit value of every fund (before the CPI requirement), or None."""
    common = frame[list(funds)].dropna().index
    return str(common.max()) if len(common) else None


def levels_window(frame, funds=FUNDS, months=HISTORY_MONTHS, required=None):
    """Month-end unit values of the last `months` + 1 months that every fund has (consecutive calendar).
    `required`: series that must also exist in the end month (monthly CPI inflation, for the real mean)."""
    common = frame[list(funds)].dropna().index
    if required is not None:
        common = common.intersection(required.dropna().index)
    end = common.max() if len(common) else None
    if end is None or pd.isna(end):
        raise DataGap("returns", [], "the funds and CPI share no month")
    return frame[list(funds)].reindex(pd.period_range(end=end, periods=months + 1, freq="M"))


def estimate(levels, pi, covariance="ledoit_wolf"):
    """Rule card R3, from the last 24 common month-end unit values and monthly CPI inflation π:
    (annual nominal mean μ·12, annual covariance Σ̂·12, geometric monthly growth g, monthly historical real mean
    μ_real, shrinkage δ). Σ̂ = Ledoit–Wolf (constant-correlation target, the B1 estimator) of nominal monthly
    returns; covariance="sample" gives the sample covariance (n − 1) for sensitivity."""
    returns = levels.pct_change(fill_method=None).iloc[1:]
    if len(returns) != HISTORY_MONTHS or not np.isfinite(returns.to_numpy()).all():
        gaps = returns.index[~np.isfinite(returns.to_numpy()).all(axis=1)]
        raise DataGap("returns", gaps, f"{HISTORY_MONTHS} consecutive common monthly returns are required "
                                       f"(missing: {[str(m) for m in gaps]})")
    infl = pi.reindex(returns.index)
    if infl.isna().any():
        gaps = infl.index[infl.isna()]
        raise DataGap("cpi", gaps, f"monthly CPI is missing for {[str(m) for m in gaps]}: "
                                   "the real-return floor cannot be computed")
    if covariance == "ledoit_wolf":
        cov, delta = ledoit_wolf_cc(returns.to_numpy())
    elif covariance == "sample":
        cov, delta = sample_cov(returns.to_numpy()), 0.0
    else:
        raise ValueError(f"covariance must be ledoit_wolf or sample, not {covariance!r}")
    growth = (levels.iloc[-1].to_numpy() / levels.iloc[0].to_numpy()) ** (1 / HISTORY_MONTHS) - 1
    return (returns.mean().to_numpy() * 12, cov * 12, growth,
            real_mean(returns, infl).to_numpy(), float(delta))


def fund_currencies(composition, funds=FUNDS):
    """{fund: {"as_of", "shares": {currency: share}}} from the ENPF currency structure — the same numbers as
    the Portfolios page (views.currency_shares), unrounded. A fund without the file is left out."""
    out = {}
    for key in funds:
        cur = (composition.get(key) or {}).get("currency")
        if cur:
            out[key] = {"as_of": cur["as_of"], "shares": currency_shares(cur["amounts"])}
    return out


def usd_vector(fund_ccy, funds=FUNDS):
    """d_USD of each fund (needed for the currency stress of every candidate portfolio). Rule card R2: the
    currency structures must share one reporting date, otherwise the stress is not computed."""
    missing = [k for k in funds if k not in fund_ccy]
    if missing:
        raise DataGap("currency", missing, f"no currency structure for {missing} in data/raw/")
    dates = sorted({fund_ccy[k]["as_of"] for k in funds})
    if len(dates) != 1:
        raise DataGap("currency_date", dates, f"the funds' currency structures have different reporting dates "
                                              f"{dates}: the currency stress needs one common date")
    return np.array([fund_ccy[k]["shares"].get("USD", 0.0) for k in funds])


def client_currency(weights, fund_ccy, amount, funds=FUNDS):
    """d_c = Σ w_i d_{i,c} for every currency, over the funds the saver holds (w_i > 0).
    Complete only when every held fund has a currency structure and all share one reporting date."""
    held = [(k, w) for k, w in zip(funds, weights) if w > 0]
    missing = [k for k, _ in held if k not in fund_ccy]
    dates = sorted({fund_ccy[k]["as_of"] for k, _ in held if k in fund_ccy})
    if missing or len(dates) != 1:
        return {"complete": False, "missing": missing, "dates": dates, "as_of": None, "currencies": []}
    codes = sorted({c for k, _ in held for c in fund_ccy[k]["shares"]})
    rows = []
    for c in codes:
        by_fund = {k: w * fund_ccy[k]["shares"].get(c, 0.0) for k, w in held}
        share = sum(by_fund.values())
        rows.append({"code": c, "share": share, "amount": amount * share, "by_fund": by_fund})
    rows.sort(key=lambda r: -r["share"])
    return {"complete": True, "missing": [], "dates": dates, "as_of": dates[0], "currencies": rows,
            "fund_shares": {k: fund_ccy[k]["shares"] for k, _ in held}}


def fx_effect(amount, usd_share, change):
    """Direct effect of a USD/KZT move s on the capital: B_USD = B·d_USD, ΔB = B·d_USD·s, B_after = B + ΔB.
    Asset prices in their own currency and the other rates stay fixed; no hedging."""
    usd_value = amount * usd_share
    effect = usd_value * change
    return {"change": change, "usd_share": usd_share, "usd_value": usd_value, "effect": effect, "after": amount + effect}


def fx_stress(rates, percentile=5, horizon_months=1, start=None, end=None):
    """Currency stress: the `percentile`-th percentile of historical h-month changes of the official
    USD/KZT rate, s_t = K_t / K_{t−h} − 1 (month-end rates; numpy's linear interpolation = Excel
    PERCENTILE.INC). `start`/`end` (months of the changes, inclusive): the approved reference period; every
    change in it must come from the official series, otherwise no value is computed (ValueError)."""
    horizon = horizon_months
    # calendar months, so a missing month-end rate leaves a gap instead of a silent two-month change
    rates = rates.reindex(pd.period_range(rates.index[0], rates.index[-1], freq="M"))
    changes = (rates / rates.shift(horizon) - 1).dropna()
    if start is not None or end is not None:
        months = pd.period_range(start or changes.index[0], end or changes.index[-1], freq="M")
        missing = [str(m) for m in months if m not in changes.index]
        if missing:
            raise DataGap("usd_kzt", missing,
                          f"the official USD/KZT series does not cover the approved period {months[0]} – "
                          f"{months[-1]} (no change for {missing[:3]}{'…' if len(missing) > 3 else ''}): "
                          "the currency stress is not computed")
        changes = changes.loc[months]
    if len(changes) < 24:
        raise DataGap("usd_kzt", [], "at least 24 historical USD/KZT changes are required")
    return {"shock": float(np.percentile(changes.to_numpy(), percentile)), "percentile": percentile,
            "horizon_months": horizon, "start": str(changes.index[0]), "end": str(changes.index[-1]),
            "observations": len(changes), "worst": float(changes.min()), "worst_month": str(changes.idxmin())}


def shock_matrix(demo, usd, fx_shock):
    """Rows = STRESSES, columns = FUNDS. The currency scenario applies the USD/KZT shock to each USD share."""
    return np.array([demo[key] for key in STRESSES[:-1]] + [(fx_shock * np.asarray(usd)).tolist()])


def retirement(age, sex, rule):
    """Months until the retirement age (savings return to NBK 10 working days before it; whole years of age)."""
    retire_age = int(rule[sex])
    return retire_age, (retire_age - age) * 12


# ---------------------------------------------------------------------------------------- selection

def _private_rows(allowed):
    """Grid rows that give no weight to a private manager the saver cannot transfer to (none open: no rows)."""
    mask = np.asarray(allowed, dtype=bool)
    if not mask.any():
        return np.zeros((0, len(PRIVATE))), mask
    return GRID[(GRID[:, ~mask] == 0).all(axis=1)], mask


def _real_annual(real_monthly):
    """Annualised historical real mean (1 + μ_real)^12 − 1 (display only; the floor is tested on the monthly mean)."""
    return (1 + real_monthly) ** 12 - 1


def portfolio_metrics(estimates, shocks, usd, weights):
    """Rule card R6 report of fixed weights: nominal return, historical real mean, volatility, stresses."""
    annual, cov, _, mu_real, _ = estimates
    w = np.asarray(weights, dtype=float)
    stress = shocks @ w
    real = float(w @ mu_real)
    return {"weights": w.tolist(), "annual_return": float(w @ annual),
            "volatility": float(np.sqrt(max(float(w @ cov @ w), 0.0))),
            "real_mean": real, "real_hist": _real_annual(real), "real_floor_ok": bool(real >= -1e-12),
            "stresses": dict(zip(STRESSES, stress.tolist())), "worst": float(stress.min()),
            "usd_share": float(w @ np.asarray(usd))}


EMPTY = {"weights": None, "private_weights": None, "annual_return": None, "volatility": None, "real_mean": None,
         "real_hist": None, "stresses": None, "worst": None, "usd_share": None}


def select(estimates, shocks, usd, nbrk, objective, limit, allowed=(True,) * len(PRIVATE), real_floor=True):
    """Rule card R3–R4: best grid portfolio for a fixed NBK share a (%), objective and stress-loss limit L (%,
    None = no limit). Feasible = transfer constraints (`allowed`), wᵀμ_real ≥ 0 (if real_floor) and
    S_worst ≥ −L. No feasible point -> status INFEASIBLE, action Do Nothing, no target weights, and `breach`
    names the constraint(s) no grid point can meet. Ties: the first grid point (the tie-break is still open).
    No private manager open to the saver: at a = 100% the single portfolio (100% NBK) is tested against the usual
    filters; below 100% the remainder cannot be placed, so INFEASIBLE with breach "no_manager" before any grid
    point is built (`candidates` = 0). `candidates`: number of portfolios tested."""
    annual, cov, _, mu_real, _ = estimates
    head = {"nbrk": nbrk, "private": 100 - nbrk, "objective": objective, "limit": limit, "real_floor": real_floor}
    rows, mask = _private_rows(allowed)
    if not mask.any():
        if nbrk < 100:
            return {**head, **EMPTY, "status": "INFEASIBLE", "action": "DO_NOTHING", "breach": ["no_manager"],
                    "candidates": 0}
        rows = np.zeros((1, len(PRIVATE)))       # a = 100%: the private part is empty, only 100% NBK is tested
    private = rows if nbrk < 100 else rows[:1]
    a = nbrk / 100
    weights = np.column_stack((np.full(len(private), a), (1 - a) * private))
    stress = weights @ shocks.T
    worst = stress.min(axis=1)
    annual_return = weights @ annual
    real = weights @ mu_real
    variance = np.maximum(np.einsum("ij,jk,ik->i", weights, cov, weights), 0)
    # Risk parity inside the private part: RC_i = q_i (Σ_p q)_i / qᵀ Σ_p q, as close as possible to 1/n
    cov_p = cov[1:, 1:][np.ix_(mask, mask)]
    q = private[:, mask]
    q_var = np.einsum("ij,jk,ik->i", q, cov_p, q)
    rc = np.divide(q * (q @ cov_p), q_var[:, None], out=np.zeros_like(q), where=q_var[:, None] > 0)
    n = max(int(mask.sum()), 1)          # no private manager: q is empty and the scores are all 0 (one portfolio)
    scores = {
        "return": -annual_return,
        "variance": variance,
        "parity": np.square(rc - 1 / n).sum(axis=1),
        "maximin": -worst,
        "equal": np.square(q - 1 / n).sum(axis=1),
    }[objective]
    floor_ok = real >= -1e-12 if real_floor else np.ones(len(private), dtype=bool)
    limit_ok = np.ones(len(private), dtype=bool) if limit is None else worst >= -limit / 100 - 1e-12
    ok = floor_ok & limit_ok
    head["candidates"] = len(private)
    if not ok.any():
        breach = ([] if floor_ok.any() else ["real_floor"]) + ([] if limit_ok.any() else ["loss_limit"])
        return {**head, **EMPTY, "status": "INFEASIBLE", "action": "DO_NOTHING",
                "breach": breach or ["real_floor", "loss_limit"]}     # each attainable alone, never together
    index = int(np.argmin(np.where(ok, scores, np.inf)))
    return {
        **head, "status": "FEASIBLE", "action": "TRANSFER", "breach": [],
        "weights": weights[index].tolist(),
        "private_weights": private[index].tolist(),
        "annual_return": float(annual_return[index]),
        "volatility": float(np.sqrt(variance[index])),
        "real_mean": float(real[index]), "real_hist": _real_annual(float(real[index])),
        "stresses": dict(zip(STRESSES, stress[index].tolist())),
        "worst": float(worst[index]),
        "usd_share": float(weights[index] @ np.asarray(usd)),
    }


def _with_loss(r, amount):
    return {**r, "loss": None if r["worst"] is None else amount * max(-r["worst"], 0)}


def compare(estimates, shocks, usd, presets, objective, limit, amount, allowed=(True,) * len(PRIVATE)):
    """The same objective, limit and real-return floor for each preset NBK share: one card per share."""
    return [_with_loss(select(estimates, shocks, usd, nbrk, objective, limit, allowed), amount) for nbrk in presets]


# ---------------------------------------------------------------------------------------- projection

def opv_cap(rule):
    """Largest monthly OPV allowed by law: rate × income cap (in minimum wages) × minimum wage."""
    return rule["rate"] * rule["income_cap_mzp"] * rule["min_wage"]


def contribution_schedule(contribution, growth_pct, growth_from, months, cap=None):
    """Monthly OPV: the current amount, raised by growth_pct from month `growth_from` (1 = first month),
    never above `cap` (the legal maximum; None = no cap)."""
    raw = [contribution * (1 + growth_pct / 100) if m >= growth_from else contribution
           for m in range(1, months + 1)]
    return raw if cap is None else [min(c, cap) for c in raw]


def _rebalance(balances, weights):
    """Transfer from NBK that brings the private funds back towards the target weights (no sale of private funds)."""
    total = float(balances.sum())
    targets = total * weights
    deficits = np.maximum(targets[1:] - balances[1:], 0)
    deficit_sum = float(deficits.sum())
    transfer = min(max(float(balances[0] - targets[0]), 0), deficit_sum)
    return {"total": total, "weights_now": (balances / total).tolist(), "targets": targets.tolist(),
            "transfer": transfer,
            "transfers": (transfer * deficits / deficit_sum).tolist() if deficit_sum else [0.0] * (len(weights) - 1)}


def profile(inputs, demo, rule, cap=None):
    """Numbers of the profile step (the frontend computes nothing). `cap`: legal maximum monthly OPV."""
    retire_age, months_left = retirement(inputs.age, inputs.sex, rule)
    horizon = max(min(demo["horizon_months"], months_left), 0)
    year = contribution_schedule(inputs.contribution, inputs.contribution_growth, inputs.growth_from_month, 12, cap)
    contributions_12m = float(sum(year))
    after = inputs.contribution * (1 + inputs.contribution_growth / 100)
    return {
        "retire_age": retire_age, "years_to_retirement": retire_age - inputs.age,
        "months_to_retirement": months_left, "horizon_months": horizon,
        "contributions_12m": contributions_12m, "contributions_to_capital": contributions_12m / inputs.amount,
        "contribution_after_growth": after if cap is None else min(after, cap),
        "contribution_cap": cap, "growth_capped": cap is not None and after > cap,
        "example_fall": demo["example_fall"], "example_after_fall": inputs.amount * (1 - demo["example_fall"]),
        # what each loss limit means for this saver, in tenge (the loss-limit cards)
        "limit_examples": [{"limit": lim, "loss": inputs.amount * lim / 100, "after": inputs.amount * (1 - lim / 100)}
                           for lim in LIMITS if lim is not None],
    }


def comparisons(estimates, shocks, usd, inputs, amount, allowed=(True,) * len(PRIVATE)):
    """Rule card R6: (1) 100% NBK, the primary benchmark (reported, not selected); (2) the same objective, NBK
    share, managers, window, covariance, grid, stresses and loss limit WITHOUT the real-return floor."""
    scenario = lambda r: None if r is None else (1 + r) / (1 + inputs.inflation / 100) - 1   # noqa: E731
    bench = portfolio_metrics(estimates, shocks, usd, [1.0] + [0.0] * len(PRIVATE))
    bench["limit_ok"] = inputs.limit is None or bench["worst"] >= -inputs.limit / 100 - 1e-12
    no_floor = select(estimates, shocks, usd, inputs.nbrk, inputs.objective, inputs.limit, allowed, real_floor=False)
    return {"benchmark": {**_with_loss(bench, amount), "real_return": scenario(bench["annual_return"])},
            "no_floor": {**_with_loss(no_floor, amount), "real_return": scenario(no_floor["annual_return"]),
                         "real_floor_ok": None if no_floor["real_mean"] is None else no_floor["real_mean"] >= -1e-12}}


def calculate(estimates, demo, inputs, fund_ccy, fx_shock, rule, allowed=(True,) * len(PRIVATE), cap=None):
    """Selected portfolio, one card per preset NBK share, the R6 comparisons, the saver's currency structure and
    the effect of a USD/KZT move, and the contributions projection to the horizon. One source of currency shares.
    INFEASIBLE -> Do Nothing (R4): no target weights, so no allocation, currency block or projection; the actual
    allocation is not known to the calculator and is not assumed. `cap`: legal maximum monthly OPV (opv_cap)."""
    usd = usd_vector(fund_ccy)
    shocks = shock_matrix(demo, usd, fx_shock)
    prof = profile(inputs, demo, rule, cap)
    result = select(estimates, shocks, usd, inputs.nbrk, inputs.objective, inputs.limit, allowed)
    amount = inputs.amount
    common = {
        "funds": list(FUNDS), "profile": prof,
        "cards": compare(estimates, shocks, usd, demo["nbrk_presets"], inputs.objective, inputs.limit, amount, allowed),
        "comparisons": comparisons(estimates, shocks, usd, inputs, amount, allowed),
        "covariance": "ledoit_wolf", "shrinkage": estimates[4],
    }
    if result["status"] == "INFEASIBLE":
        return {**result, **common, "initial": None, "loss": None, "real_return": None,
                "currency": None, "fx": None, "fx_effect": None, "months": [], "year": None,
                "total": None, "contributions": None, "investment_income": None, "final_weights": None,
                "targets": None, "transfer": None, "transfers": None}
    weights = np.array(result["weights"])
    balances = weights * amount
    initial = balances.tolist()
    horizon = prof["horizon_months"]
    schedule = contribution_schedule(inputs.contribution, inputs.contribution_growth, inputs.growth_from_month, horizon, cap)
    months, contributions, year = [], 0.0, None
    for i, month in enumerate(pd.period_range(demo["forecast_start"], periods=horizon, freq="M"), start=1):
        contribution = schedule[i - 1]
        balances *= 1 + estimates[2]
        balances[0] += contribution            # new OPV go to NBK at month-end
        contributions += contribution
        months.append({"month": str(month), "balances": balances.tolist(), "contribution": contribution,
                       "total": float(balances.sum())})
        if i == min(12, horizon):              # one year after the transfer (or retirement, if sooner)
            year = {"month": str(month), "months": i, "contributions": contributions,
                    "income": float(balances.sum()) - amount - contributions, **_rebalance(balances, weights)}
    end = _rebalance(balances, weights) if horizon else {"total": amount, "weights_now": weights.tolist(),
                                                          "targets": initial, "transfer": 0.0,
                                                          "transfers": [0.0] * (len(FUNDS) - 1)}
    currency = client_currency(weights, fund_ccy, amount)
    usd_share = next((c["share"] for c in currency["currencies"] if c["code"] == "USD"), 0.0)
    fx = fx_effect(amount, usd_share, inputs.fx_change / 100) if currency["complete"] else None
    return {
        **result, **common,
        "initial": initial,
        "loss": amount * max(-result["worst"], 0),
        "real_return": (1 + result["annual_return"]) / (1 + inputs.inflation / 100) - 1,
        "currency": currency, "fx": fx, "fx_effect": fx["effect"] if fx else None,
        "months": months, "year": year,
        "total": end["total"], "contributions": contributions,
        "investment_income": end["total"] - amount - contributions,
        "final_weights": end["weights_now"], "targets": end["targets"],
        "transfer": end["transfer"], "transfers": end["transfers"],
    }


def comparison_rows(estimates, demo, usd, fx_shock):
    """125 scenarios (5 NBK shares × 5 objectives × 5 limits) for the Excel download, with the real-return floor;
    an INFEASIBLE scenario is Do Nothing and has no weights. Columns: COMPARISON_HEADER."""
    shocks = shock_matrix(demo, usd, fx_shock)
    for nbrk, objective, limit in product((0, 25, 50, 75, 100), OBJECTIVES, LIMITS):
        r = select(estimates, shocks, usd, nbrk, objective, limit)       # with the real-return floor (R4)
        stresses = r["stresses"].values() if r["stresses"] else [None] * len(STRESSES)
        yield (nbrk, objective, limit if limit is not None else "Unlimited", r["status"],
               "Do Nothing" if r["action"] == "DO_NOTHING" else "Transfer", ", ".join(r["breach"]),
               *(r["weights"] or [None] * len(FUNDS)), r["annual_return"], r["real_hist"], r["volatility"],
               r["worst"], *stresses, r["usd_share"])


COMPARISON_HEADER = ("NBRK target (%)", "Objective", "Loss limit (%)", "Status", "Action", "Breach", *FUNDS,
                     "Annual return", "Real return (historical mean, annualised)", "Volatility", "Worst stress",
                     *STRESSES, "USD share")
