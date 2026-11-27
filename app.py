"""
app.py — the product, one command:  python app.py   ->  http://127.0.0.1:8000

Serves the compiled React frontend (frontend/dist/, committed — no Node.js needed to run) and a JSON
API. Rule from the brief: NO calculations here. Every number comes from pfe.core (views, evidence,
forecast, eligibility) on the fixed data snapshot in data/raw/ (no download at start; update with
`python scripts/fetch_data.py`). Managers, colours and legal status come from config/ipm_registry.yaml
(product v3). The Rule Lab payload is built by the same function that writes evidence/.
"""

import argparse
import functools
import hashlib
import json
import webbrowser
from datetime import date

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from pfe import config
from pfe.core import eligibility as elig
from pfe.core import views
from pfe.core import rule as rule_module
from pfe.data import enpf, registry, trials
from pfe.data.rulelab import build_rule_lab, strategy_cfg, strategy_data, strategy_pack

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
