"""
app.py — the product, one command:  python app.py   ->  http://127.0.0.1:8000

Serves the compiled React frontend (frontend/dist/, committed — no Node.js needed to run) and a JSON
API. Rule from the brief: NO calculations here. Every number comes from pfe.core (views, evidence, advisor,
forecast, eligibility); this file only validates inputs, picks the data and formats files (Excel).
Portfolio calculations use pfe.core on the fixed data snapshot in data/raw/ (no download at start; update with
`python scripts/fetch_data.py`). Managers, colours and legal status come from config/ipm_registry.yaml
(product v3). The Rule Lab payload is built by the same function that writes evidence/.
"""

import argparse
import functools
import hashlib
from io import BytesIO
import json
import webbrowser
from datetime import date

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import openpyxl

from pfe import config
from pfe.core import advisor
from pfe.core import evidence
from pfe.core import profile as personal_core
from pfe.core import eligibility as elig
from pfe.core import metrics
from pfe.core import views
from pfe.core import rule as rule_module
from pfe.data import cards, enpf, registry, trials
from pfe.data.rulelab import build_rule_lab, strategy_cfg, strategy_data, strategy_pack
from pfe.data.validate import DataValidationError

DIST = config.ROOT / "frontend" / "dist"
BOOT = {"block": config.BOOTSTRAP_BLOCK, "draws": config.BOOTSTRAP_DRAWS,
        "seed": config.BOOTSTRAP_SEED, "level": config.CONFIDENCE}
if registry.benchmark_key() != config.BENCHMARK:
    raise RuntimeError("config/ipm_registry.yaml: the benchmark's data_key must equal config.BENCHMARK")

app = FastAPI(title="Pension Fund Evaluator", docs_url="/api/docs", openapi_url="/api/openapi.json")


def managers() -> list[str]:
    return registry.manager_keys()


def labels() -> dict:
    return registry.labels()


# ---------------------------------------------------------------------
# Snapshot (cached per data/raw/ signature: a refresh is picked up without a restart)
# ---------------------------------------------------------------------

@functools.lru_cache(maxsize=2)
def _snapshot(signature: tuple):
    frame, infos, join = enpf.build_monthly_dataset()
    return frame, infos, join, enpf.load_composition()


def snapshot():
    return _snapshot(enpf.snapshot_signature())


def _preset(window: str):
    if window not in config.WINDOW_PRESETS:
        raise HTTPException(400, f"window must be one of {list(config.WINDOW_PRESETS)}")
    return config.WINDOW_PRESETS[window]


def _manager(key: str) -> str:
    if key not in managers():
        raise HTTPException(400, f"manager must be one of {managers()}")
    return key


def _keys(keys: str | None) -> tuple | None:
    """Comma-separated ticked funds (benchmark allowed) -> tuple in register order; None = not given."""
    if keys is None:
        return None
    asked = [k for k in keys.split(",") if k]
    allowed = [config.BENCHMARK] + managers()
    bad = [k for k in asked if k not in allowed]
    if bad:
        raise HTTPException(400, f"unknown fund(s) {bad}; allowed: {allowed}")
    return tuple(k for k in allowed if k in asked)


def _common(fn, *args):
    try:
        return fn(*args)
    except ValueError as e:                     # e.g. the ticked funds share no month
        raise HTTPException(400, str(e))


@functools.lru_cache(maxsize=64)
def _overview(sig, manager, keys, window, mode, amount):
    frame, *_ = _snapshot(sig)
    compared = managers() if keys is None else [k for k in keys if k != config.BENCHMARK]
    return views.overview(frame, manager, compared, config.BENCHMARK, _preset(window), mode, amount,
                          enpf.CPI_COL, enpf.RF_COL, BOOT, selected=None if keys is None else list(keys))


@functools.lru_cache(maxsize=64)
def _risk(sig, manager, keys, window, amount):
    frame, *_ = _snapshot(sig)
    return views.risk(frame, manager, config.BENCHMARK, _preset(window), amount, enpf.CPI_COL, enpf.RF_COL,
                      config.RISK_LEVELS, keys=None if keys is None else list(keys))


@functools.lru_cache(maxsize=128)
def _split(sig, manager, keys, window, amount, share):
    frame, *_ = _snapshot(sig)
    return views.split(frame, manager, config.BENCHMARK, _preset(window), amount, share, enpf.CPI_COL, enpf.RF_COL,
                       keys=None if keys is None else list(keys))


def _with_focus(manager: str | None, keys: tuple | None) -> tuple | None:
    """The headline manager is always part of the compared set."""
    if keys is not None and manager is not None and manager not in keys:
        raise HTTPException(400, "manager must be one of the ticked funds (keys)")
    return keys


# ---------------------------------------------------------------------
# API
# ---------------------------------------------------------------------

def _entities(frame) -> list[dict]:
    rets = views.monthly_returns(frame, [config.BENCHMARK] + managers(), enpf.CPI_COL, enpf.RF_COL)
    cov = views.coverage(rets, [config.BENCHMARK] + managers())
    keep = ("id", "data_key", "display_name", "kind", "colour", "colour_dark", "line_width", "portfolio_type", "logo",
            "custodian", "transfer_status", "status_since", "status_note", "status_note_i18n", "status_severity",
            "source", "as_of", "verified", "notes")
    out = []
    for e in registry.entities():
        c = cov.get(e["data_key"])
        out.append({**{k: e.get(k) for k in keep}, "coverage": c,
                    "default_selected": e["kind"] == "benchmark"})   # only ENPF/NBK ticked at start
    return out


@app.get("/api/meta")
def meta():
    frame, infos, join, comp = snapshot()
    reg, rules = registry.load_registry(), registry.load_rules()
    n_trials = len(trials.load_trials())
    sig = hashlib.sha1(repr(enpf.snapshot_signature()).encode()).hexdigest()[:10]
    rets = views.monthly_returns(frame, [config.BENCHMARK], enpf.CPI_COL, enpf.RF_COL)
    window_dates = {}
    for name, months in config.WINDOW_PRESETS.items():
        start, end = views.window_bounds(rets, config.BENCHMARK, months)
        window_dates[name] = {"start": str(start), "end": str(end)}
    names = labels()
    return {
        "managers": [{"key": k, "label": names[k]} for k in managers()],
        "benchmark": {"key": config.BENCHMARK, "label": names[config.BENCHMARK]},
        "entities": _entities(frame),
        "registry": {"as_of": reg["registry_as_of"], "source": reg["registry_source"],
                     "scenario_colour": reg["scenario_colour"], "scenario_colour_dark": reg["scenario_colour_dark"],
                     "scenario_line_width": reg.get("scenario_line_width", 3)},
        "transfer_rule": registry.fact("transfer_up_to_100pct", rules),
        "retirement_rule": registry.fact(RETIREMENT_FACT, rules),
        "opv_rule": _opv_rule(rules),
        "advisor_horizon": ADVISOR_DEMO["horizon_months"], "advisor_defaults": ADVISOR_DEMO["slider_defaults"],
        "advisor_rule_card": cards.read_rule_card(cards.ADVISOR_RULE_CARD),
        "windows": list(config.WINDOW_PRESETS), "default_window": config.DEFAULT_WINDOW, "window_dates": window_dates,
        "as_of": join["common_last_month"], "pull_dates": sorted({i["pull_date"] for i in infos}),
        "trials": n_trials, "rule_defined": rule_module.RULE_DEFINED, "snapshot": sig,
        "offline": True, "confidence": config.CONFIDENCE,
        "forecast_limits": {"min_age": config.FORECAST["min_age"], "max_retire_age": config.FORECAST["max_retire_age"]},
        "sources": [{k: i.get(k) for k in ("key", "label", "source", "file", "pull_date", "first_month",
                                            "last_month", "first_date", "last_date", "rows")} for i in infos],
        "join": join,
    }


@app.get("/api/eligibility")
def eligibility(age: int | None = Query(None, ge=18, le=100),
                sex: str = Query("unspecified", pattern="^(male|female|unspecified)$"),
                on_date: date | None = None):
    """Who can transfer where (product v3 §3). on_date defaults to today (F6: look from now)."""
    frame, *_ = snapshot()
    with_data = {k for k in [config.BENCHMARK] + managers() if k in frame and frame[k].notna().sum() > 1}
    return elig.eligibility_all(registry.entities(), age, sex, on_date or date.today(), with_data)


@app.get("/api/overview")
def overview(manager: str | None = None, keys: str | None = None, window: str = config.DEFAULT_WINDOW,
             mode: str = Query("nominal", pattern="^(nominal|real)$"), amount: float = Query(1_000_000, gt=0)):
    """`keys`: ticked funds (comma-separated) -> one common window; omitted -> GA1 view of every manager."""
    m = None if manager is None else _manager(manager)
    if m is None and keys is None:
        m = managers()[0]
    ks = _with_focus(m, _keys(keys))
    return _common(_overview, enpf.snapshot_signature(), m, ks, window, mode, float(amount))


@app.get("/api/risk")
def risk(manager: str = "BCC", keys: str | None = None, window: str = config.DEFAULT_WINDOW,
         amount: float = Query(1_000_000, gt=0)):
    m = _manager(manager)
    return _common(_risk, enpf.snapshot_signature(), m, _with_focus(m, _keys(keys)), window, float(amount))


@functools.lru_cache(maxsize=2)
def _strategy_pack(sig):
    frame, *_ = _snapshot(sig)
    return strategy_pack(frame)


@functools.lru_cache(maxsize=64)
def _strategy(sig, age, sex, amount):
    frame, *_ = _snapshot(sig)
    rets, pi, rf, bench = strategy_data(frame)
    statuses = eligibility(age, sex, None)["statuses"]
    allowed = {k for k, s in statuses.items() if s["allocatable"]}
    pack = _strategy_pack(sig)
    cfg = strategy_cfg()
    return {
        "today": views.strategy_today(rets, pi, bench, allowed, cfg, amount),
        "backtest": views.strategy_backtest(pack, rf, pi, amount, test_locked=not config.TEST_OPENED),
        "params": {k: cfg[k] for k in ("version", "lookback", "lookback_neighbours", "covariance", "real_floor",
                                       "min_history", "rebalance_every", "execution_delay")},
        "windows": config.WINDOWS, "costs": config.COSTS, "benchmark": bench,
        "excluded_by_register": [e["data_key"] for e in registry.entities()
                                 if e["kind"] == "ipm" and e["transfer_status"] in cfg["exclude_status"]],
    }


ADVISOR_DEMO = json.loads((config.ROOT / "config" / "advisor_demo.json").read_text(encoding="utf-8"))
RETIREMENT_FACT = "retirement_age_return_to_nbk"
OPV_CAP_FACT = "opv_income_cap"


def _opv_rule(rules=None):
    """The OPV income-cap fact plus the maximum monthly OPV computed by the core."""
    fact = registry.fact(OPV_CAP_FACT, rules)
    return {**fact, "max_contribution": advisor.opv_cap(fact)}


class AdvisorInputs(BaseModel):
    age: int = Field(30, ge=18, le=100)
    # "unspecified" and amount 0 are accepted only by objective "personal" (checked in advisor_result)
    sex: str = Field("male", pattern="^(male|female|unspecified)$")
    amount: float = Field(10_000_000, ge=0, le=1e15)
    contribution: float = Field(60_000, ge=0, le=1e12)
    contribution_growth: float = Field(10, ge=-100, le=1000)
    growth_from_month: int = Field(13, ge=1, le=ADVISOR_DEMO["horizon_months"])
    nbrk: float = Field(25, ge=0, le=100)
    objective: str = "variance"     # not "equal": with three open managers it depends on the open tie-break
    limit: int | None = None
    inflation: float = Field(ADVISOR_DEMO["slider_defaults"]["inflation"], gt=-100, le=1000)
    fx_change: float = Field(ADVISOR_DEMO["slider_defaults"]["fx_change"], ge=-100, le=1000)
    # Personalized Strategy (objective "personal", DECISIONS #58); ignored by the five other objectives
    income_mode: str = Field("opv", pattern="^(opv|salary)$")
    salary: float | None = Field(None, ge=0, le=1e13)
    still_employed: bool = True
    rt_answers: list[float] | None = Field(None, min_length=3, max_length=3)
    nbrk_mode: str = Field("manual", pattern="^(manual|auto)$")
    current_weights: dict[str, float] | None = None      # % per fund (FUNDS keys), sum 100


@functools.lru_cache(maxsize=2)
def _advisor_inputs(signature):
    """Rule card R2–R3 (RULE_CARD_ADVISOR.md): nominal mean, Ledoit–Wolf covariance and historical real mean
    (last 24 common months of ENPF unit values and CPI), each fund's currency structure (ENPF, the Portfolios
    page's numbers) and the USD/KZT stress over the rule card's reference period (official NBK rates)."""
    frame, *_, comp = _snapshot(signature)
    pi = metrics.inflation(frame[enpf.CPI_COL].dropna())
    levels = advisor.levels_window(frame, required=pi)
    fund_ccy = advisor.fund_currencies(comp)
    rates, rates_info = enpf.load_usd_kzt()
    fx = {**advisor.fx_stress(rates, **ADVISOR_DEMO["fx_stress"]), "source": rates_info["source"],
          "file": rates_info["file"], "pull_date": rates_info["pull_date"]}
    estimates = advisor.estimate(levels, pi)
    # actual window; latest_return_month > end means newer fund returns wait for CPI
    open_ipms = registry.strategy_universe(config.STRATEGY["exclude_status"])
    counts = {k: int(frame[k].pct_change(fill_method=None).notna().sum()) for k in open_ipms if k in frame}
    history = {"start": str(levels.index[1]), "end": str(levels.index[-1]), "months": advisor.HISTORY_MONTHS,
               "latest_return_month": advisor.latest_return_month(frame),
               "covariance": "ledoit_wolf", "shrinkage": estimates[4],
               "outside_universe": advisor.outside_universe(open_ipms, counts)}
    return estimates, fund_ccy, fx, history


def _advisor_data():
    """Inputs of the Strategy tab. A missing series -> 503 with status DATA_MISSING (never INFEASIBLE:
    that status means the calculation ran and no tested portfolio met the constraints)."""
    try:
        estimates, fund_ccy, fx, history = _advisor_inputs(enpf.snapshot_signature())
        return estimates, fund_ccy, advisor.usd_vector(fund_ccy), fx, history
    except advisor.DataGap as exc:
        detail = {"status": "DATA_MISSING", "code": "data_missing", "series": exc.series,
                  "missing": exc.missing, "message": str(exc)}
    except (ValueError, OSError, DataValidationError) as exc:      # e.g. a raw file missing from data/raw/
        detail = {"status": "DATA_MISSING", "code": "data_missing", "series": "snapshot",
                  "missing": [], "message": str(exc)}
    raise HTTPException(503, detail)


@app.post("/api/advisor")
def advisor_result(inputs: AdvisorInputs):
    """Strategy tab: NBK share + objective + stress-loss limit -> private split, cards per NBK share, projection.
    objective "personal": the Personalized Strategy tab (pfe.core.profile)."""
    if inputs.objective == "personal":
        return _personal(inputs)
    if inputs.objective not in advisor.OBJECTIVES or inputs.limit not in advisor.LIMITS:
        raise HTTPException(422, {"code": "invalid", "message": "Unsupported objective or loss limit."})
    if inputs.sex not in ("male", "female") or inputs.amount <= 0:
        raise HTTPException(422, {"code": "invalid", "message": "Sex (male/female) and savings above 0 are required."})
    rule = registry.fact(RETIREMENT_FACT)
    if inputs.age >= rule[inputs.sex]:
        raise HTTPException(422, {"code": "retirement_age",
                                  "message": f"At {inputs.age} savings are already back with the National Bank "
                                             f"(retirement age {rule[inputs.sex]})."})
    opv = _opv_rule()
    if inputs.contribution > opv["max_contribution"]:
        raise HTTPException(422, {"code": "opv_cap",
                                  "message": f"Monthly OPV cannot exceed {opv['max_contribution']:,.0f} ₸ "
                                             f"(10% of income capped at {opv['income_cap_mzp']} minimum wages)."})
    estimates, fund_ccy, _, fx, history = _advisor_data()
    statuses = eligibility(inputs.age, inputs.sex, None)["statuses"]
    allowed = [statuses[k]["allocatable"] for k in advisor.PRIVATE]
    # the projection starts in the current calendar month (was a fixed "2026-12" in the demo config)
    demo = {**ADVISOR_DEMO, "forecast_start": date.today().strftime("%Y-%m")}
    res = advisor.calculate(estimates, demo, inputs, fund_ccy, fx["shock"], rule, allowed,
                            opv["max_contribution"])
    res["excluded"] = [{"key": k, "status": statuses[k]["status"]} for k, ok in zip(advisor.PRIVATE, allowed) if not ok]
    res.update(history=history, usd_as_of=max(c["as_of"] for c in fund_ccy.values()), fx_stress=fx,
               retirement_rule=rule, opv_rule=opv)
    return res


@functools.lru_cache(maxsize=2)
def _personal_returns(signature):
    """Monthly returns of the Advisor funds over their whole history (recovery filter of the personal mode)."""
    frame, *_ = _snapshot(signature)
    return frame[list(advisor.FUNDS)].pct_change(fill_method=None)


PERSONAL = ADVISOR_DEMO["personal"]
PERSONAL_MODEL_VERSION = "personal-1.0"


def _refuse(code, message):
    raise HTTPException(422, {"code": code, "message": message})


def _personal(inputs: AdvisorInputs):
    """Personalized Strategy (queue 1 of the brief, DECISIONS #58): every number from pfe.core.profile."""
    if inputs.limit not in advisor.LIMITS:
        _refuse("invalid", "Unsupported loss limit.")
    nbrk = None if inputs.nbrk_mode == "auto" else inputs.nbrk
    if nbrk is not None and (nbrk % 5 or not 0 <= nbrk <= 100):
        _refuse("invalid", "The NBK share must be 0–100% in steps of 5.")
    current = None
    if inputs.current_weights is not None:
        cw = inputs.current_weights
        if set(cw) - set(advisor.FUNDS) or any(v < 0 for v in cw.values()) or abs(sum(cw.values()) - 100) > 0.01:
            _refuse("current_weights", f"Current weights must be ≥ 0, use the funds {list(advisor.FUNDS)} and sum to 100%.")
        current = [cw.get(k, 0.0) / 100 for k in advisor.FUNDS]
    rule = registry.fact(RETIREMENT_FACT)
    opv = _opv_rule()
    typed = inputs.salary if inputs.income_mode == "salary" else inputs.contribution
    if inputs.still_employed and (typed is None or typed <= 0):
        _refuse("contribution", "Enter the monthly OPV or salary (above 0), or answer that you no longer work.")
    try:
        contrib = personal_core.contribution_summary(inputs.income_mode, typed or 0.0, inputs.still_employed,
                                                     opv["max_contribution"], bool(opv.get("verified")), opv["rate"])
    except ValueError:
        _refuse("opv_cap", f"Monthly OPV cannot exceed {opv['max_contribution']:,.0f} ₸.")
    try:
        personal_core.risk_tolerance(inputs.rt_answers)       # validates; None while not all answered
    except ValueError:
        _refuse("rt_answers", "Each risk answer is 0, 0.5 or 1.")
    ret = personal_core.years_to_retirement(inputs.age, inputs.sex, rule)
    today = date.today().strftime("%Y-%m")
    inp = personal_core.inputs(savings=inputs.amount, contribution=contrib, years=ret["years"],
                               months_left=ret["months"], answers=inputs.rt_answers, limit=inputs.limit, nbrk=nbrk,
                               current=current)
    info = {"model_version": PERSONAL_MODEL_VERSION, "retirement": ret, "retirement_rule": rule, "opv_rule": opv,
            "input_source": "typed"}
    if ret["years"] <= 0:                                   # rule 1: PAYOUT, no calculation
        return evidence.finite({**personal_core.personal(None, None, None, None, inp, PERSONAL, (), today), **info})
    estimates, fund_ccy, usd, fx, history = _advisor_data()
    statuses = eligibility(inputs.age, inputs.sex, None)["statuses"]
    allowed = [statuses[k]["allocatable"] for k in advisor.PRIVATE]
    shocks = advisor.shock_matrix(ADVISOR_DEMO, usd, fx["shock"])
    unverified = [f["id"] for f in (rule, opv) if not f.get("verified")
                  and (f is rule or contrib["capped"])]
    res = personal_core.personal(estimates, shocks, usd, _personal_returns(enpf.snapshot_signature()), inp,
                                 PERSONAL, allowed, today, unverified)
    res.update(info, history=history, fx_stress=fx, usd_as_of=max(c["as_of"] for c in fund_ccy.values()),
               excluded=[{"key": k, "status": statuses[k]["status"]} for k, ok in zip(advisor.PRIVATE, allowed) if not ok],
               data_version={"returns_to": history["latest_return_month"], "estimates_to": history["end"],
                             "usd_as_of": max(c["as_of"] for c in fund_ccy.values())},
               calculation_windows={"estimates": {"start": history["start"], "end": history["end"],
                                                  "months": history["months"]}},
               shock_values={k: v for k, v in zip(advisor.STRESSES, shocks.tolist())})
    return evidence.finite(res)


@app.get("/api/advisor/scenarios.xlsx")
def advisor_scenarios():
    estimates, fund_ccy, usd, fx, history = _advisor_data()
    usd_as_of = max(c["as_of"] for c in fund_ccy.values())
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Scenarios"
    sheet.append(list(advisor.COMPARISON_HEADER))
    for row in advisor.comparison_rows(estimates, ADVISOR_DEMO, usd, fx["shock"]):
        sheet.append(row)
        for cell in sheet[sheet.max_row][6:]:
            cell.number_format = "0.00%"
    sheet.freeze_panes = "G2"
    sheet.auto_filter.ref = sheet.dimensions
    assumptions = book.create_sheet("Inputs")
    assumptions.append(["Parameter", *advisor.FUNDS])
    assumptions.append(["Annual return (ENPF, mean × 12)", *estimates[0].tolist()])
    assumptions.append([f"Annual volatility (ENPF, Ledoit–Wolf δ = {estimates[4]:.3f}, √(Σ̂ × 12))",
                        *(estimates[1].diagonal() ** 0.5).tolist()])
    assumptions.append(["Historical real mean (monthly, CPI-deflated; floor wᵀμ ≥ 0)", *estimates[3].tolist()])
    assumptions.append([f"USD share (ENPF currency structure, {usd_as_of})", *usd.tolist()])
    for key in advisor.STRESSES[:-1]:
        assumptions.append([f"{key} (expert shock)", *ADVISOR_DEMO[key]])
    assumptions.append(["History", f"{history['start']} – {history['end']} ({history['months']} monthly returns)"])
    assumptions.append(["FX stress (USD/KZT change × USD share)", fx["shock"],
                        f"{fx['percentile']}th percentile of {fx['horizon_months']}-month changes of the official "
                        f"USD/KZT rate, {fx['start']} – {fx['end']} ({fx['observations']} observations, NBK; "
                        "rule card R7, PERCENTILE.INC)"])
    assumptions.append(["Rules", "RULE_CARD_ADVISOR.md (B1 — Updated Rule Card); ties: first grid point "
                        "(tie-break not yet approved)"])
    output = BytesIO()
    book.save(output)
    return Response(output.getvalue(),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="advisor-scenarios.xlsx"'})


@app.get("/api/strategy")
def strategy(age: int | None = Query(None, ge=18, le=100),
             sex: str = Query("unspecified", pattern="^(male|female|unspecified)$"),
             amount: float = Query(1_000_000, gt=0)):
    """The team's strategy B1: today's recommended split for this saver + how the rule did on past months
    (train + validation while the test period is closed). Not advice; historical data, not a forecast."""
    return _strategy(enpf.snapshot_signature(), age, sex, float(amount))


@app.get("/api/composition")
def composition():
    *_, comp = snapshot()
    return views.composition(comp, enpf.composition_map(), labels())


@app.get("/api/split")
def split(manager: str = "BCC", keys: str | None = None, window: str = config.DEFAULT_WINDOW,
          amount: float = Query(1_000_000, gt=0), share: float = Query(0.5, ge=0, le=1)):
    m = _manager(manager)
    return _common(_split, enpf.snapshot_signature(), m, _with_focus(m, _keys(keys)), window, float(amount), float(share))


class MixIn(BaseModel):
    weights_pct: dict[str, float] = Field(default_factory=dict)  # private manager -> % of savings (0–100)
    keys: list[str] = Field(default_factory=list)                # ticked funds (common window, presets)
    window: str = config.DEFAULT_WINDOW
    amount: float = Field(1_000_000, gt=0)
    rebalance: str = Field("none", pattern="^(none|annual)$")
    age: int | None = Field(None, ge=18, le=100)
    sex: str = Field("unspecified", pattern="^(male|female|unspecified)$")


@app.post("/api/mix")
def mix(inp: MixIn):
    """The saver's pension mix (product v3 §5): HYPOTHETICAL historical simulation, ENPF/NBK gets the rest."""
    frame, *_ = snapshot()
    keys = list(_keys(",".join(inp.keys)) or ())
    unknown = [k for k in inp.weights_pct if k not in managers()]
    if unknown:
        raise HTTPException(400, f"weights only for private managers {managers()}; got {unknown}")
    el = eligibility(inp.age, inp.sex, None)["statuses"]
    locked = frozenset(k for k, s in el.items() if not s["allocatable"])
    available = [k for k in keys if el[k]["status"] == "available"]
    from pfe.core.mix import MixError
    try:
        res = views.mix(frame, inp.weights_pct, keys, config.BENCHMARK, _preset(inp.window), inp.amount, enpf.CPI_COL,
                        enpf.RF_COL, BOOT, inp.rebalance, locked, available, config.MIX_EXAMPLE)
    except MixError as e:
        raise HTTPException(422, {"code": e.code, "message": str(e)})
    except ValueError as e:
        raise HTTPException(400, str(e))
    res["one_year_rule"] = registry.fact("one_year_before_next_change")
    res["several_ipms_rule"] = registry.fact("transfer_to_several_ipms")
    return res


class ForecastIn(BaseModel):
    manager: str = "BCC"
    age: int = Field(35, ge=config.FORECAST["min_age"], le=config.FORECAST["max_retire_age"] - 1)
    retire_age: int = Field(63, ge=config.FORECAST["min_age"] + 1, le=config.FORECAST["max_retire_age"])
    balance: float = Field(3_000_000, ge=0)
    salary: float = Field(400_000, ge=0)
    contribution_rate: float = Field(config.FORECAST["opv_rate"], ge=0, le=0.5)
    share: float = Field(0.5, ge=0, le=1)


@app.post("/api/forecast")
def forecast(inp: ForecastIn):
    if inp.retire_age <= inp.age:
        raise HTTPException(400, "retirement age must be above the current age")
    frame, *_ = snapshot()
    res = views.forecast(frame, _manager(inp.manager), config.BENCHMARK, enpf.CPI_COL, enpf.RF_COL,
                         inp.model_dump(exclude={"manager"}), config.FORECAST)
    res["transfer_rule"] = registry.fact("transfer_up_to_100pct")
    return res


@app.get("/api/rulelab")
def rulelab():
    return build_rule_lab()          # the same function writes evidence/rule_lab.json


@app.get("/api/trials")
def trials_table():
    df = trials.load_trials()
    return {"columns": list(df.columns), "rows": json.loads(df.to_json(orient="records"))}


# ---------------------------------------------------------------------
# Frontend (single-page app)
# ---------------------------------------------------------------------

if (DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    if path.startswith("api/"):
        raise HTTPException(404)
    root = DIST.resolve()
    f = (DIST / path).resolve()
    # Serve only files inside frontend/dist/ (no "../" or encoded "%2f" escapes — code review 2026-11-20)
    if path and f.is_file() and f.is_relative_to(root):
        return FileResponse(f)
    index = DIST / "index.html"
    if not index.exists():
        return JSONResponse({"error": "frontend/dist/ is missing: run `npm run build` in frontend/"}, status_code=500)
    return FileResponse(index)


def main():
    import uvicorn
    p = argparse.ArgumentParser(description="Pension Fund Evaluator")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--no-browser", action="store_true")
    args = p.parse_args()
    url = f"http://127.0.0.1:{args.port}"
    print(f"Pension Fund Evaluator: {url}  (offline, data snapshot in data/raw/; Ctrl+C to stop)")
    if not args.no_browser:
        webbrowser.open(url)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
