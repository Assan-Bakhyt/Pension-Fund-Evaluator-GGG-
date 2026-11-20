"""
app.py — the product, one command:  python app.py   ->  http://127.0.0.1:8000

Serves the compiled React frontend (frontend/dist/, committed — no Node.js needed to run) and a JSON
API. Rule from the brief: NO calculations here. Every number comes from pfe.core (views, evidence,
forecast) on the fixed data snapshot in data/raw/ (no download at start; update with
`python scripts/fetch_data.py`). The Rule Lab payload is built by the same function that writes evidence/.
"""

import argparse
import functools
import hashlib
import json
import webbrowser

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from pfe import config
from pfe.core import views
from pfe.core import rule as rule_module
from pfe.data import enpf, trials
from pfe.data.rulelab import build_rule_lab

DIST = config.ROOT / "frontend" / "dist"
LABELS = {k: v["label"] for k, v in enpf.MANAGERS.items()}
LABELS[config.BENCHMARK] = "ENPF / NBK"
BOOT = {"block": config.BOOTSTRAP_BLOCK, "draws": config.BOOTSTRAP_DRAWS,
        "seed": config.BOOTSTRAP_SEED, "level": config.CONFIDENCE}

app = FastAPI(title="Pension Fund Evaluator", docs_url="/api/docs", openapi_url="/api/openapi.json")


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
    if key not in config.CHOICES:
        raise HTTPException(400, f"manager must be one of {config.CHOICES}")
    return key


@functools.lru_cache(maxsize=64)
def _overview(sig, manager, window, mode, amount):
    frame, *_ = _snapshot(sig)
    return views.overview(frame, manager, config.CHOICES, config.BENCHMARK, _preset(window), mode, amount,
                          enpf.CPI_COL, enpf.RF_COL, BOOT)


@functools.lru_cache(maxsize=64)
def _risk(sig, manager, window, amount):
    frame, *_ = _snapshot(sig)
    return views.risk(frame, manager, config.BENCHMARK, _preset(window), amount, enpf.CPI_COL, enpf.RF_COL,
                      config.RISK_LEVELS)


# ---------------------------------------------------------------------
# API
# ---------------------------------------------------------------------

@app.get("/api/meta")
def meta():
    frame, infos, join, comp = snapshot()
    n_trials = len(trials.load_trials())
    sig = hashlib.sha1(repr(enpf.snapshot_signature()).encode()).hexdigest()[:10]
    rets = views.monthly_returns(frame, [config.BENCHMARK], enpf.CPI_COL, enpf.RF_COL)
    window_dates = {}
    for name, months in config.WINDOW_PRESETS.items():
        start, end = views.window_bounds(rets, config.BENCHMARK, months)
        window_dates[name] = {"start": str(start), "end": str(end)}
    return {
        "managers": [{"key": k, "label": LABELS[k]} for k in config.CHOICES],
        "benchmark": {"key": config.BENCHMARK, "label": LABELS[config.BENCHMARK]},
        "windows": list(config.WINDOW_PRESETS), "default_window": config.DEFAULT_WINDOW, "window_dates": window_dates,
        "as_of": join["common_last_month"], "pull_dates": sorted({i["pull_date"] for i in infos}),
        "trials": n_trials, "rule_defined": rule_module.RULE_DEFINED, "snapshot": sig,
        "offline": True, "confidence": config.CONFIDENCE,
        "sources": [{k: i.get(k) for k in ("key", "label", "source", "file", "pull_date", "first_month",
                                            "last_month", "first_date", "last_date", "rows")} for i in infos],
        "join": join,
    }


@app.get("/api/overview")
def overview(manager: str = "BCC", window: str = config.DEFAULT_WINDOW,
             mode: str = Query("nominal", pattern="^(nominal|real)$"), amount: float = Query(1_000_000, gt=0)):
    return _overview(enpf.snapshot_signature(), _manager(manager), window, mode, float(amount))


@app.get("/api/risk")
def risk(manager: str = "BCC", window: str = config.DEFAULT_WINDOW, amount: float = Query(1_000_000, gt=0)):
    return _risk(enpf.snapshot_signature(), _manager(manager), window, float(amount))


@app.get("/api/composition")
def composition():
    *_, comp = snapshot()
    return views.composition(comp, enpf.composition_map(), LABELS)


@functools.lru_cache(maxsize=128)
def _split(sig, manager, window, amount, share):
    frame, *_ = _snapshot(sig)
    return views.split(frame, manager, config.BENCHMARK, _preset(window), amount, share, enpf.CPI_COL, enpf.RF_COL)


@app.get("/api/split")
def split(manager: str = "BCC", window: str = config.DEFAULT_WINDOW, amount: float = Query(1_000_000, gt=0),
          share: float = Query(0.5, ge=0, le=1)):
    return _split(enpf.snapshot_signature(), _manager(manager), window, float(amount), float(share))


class ForecastIn(BaseModel):
    manager: str = "BCC"
    age: int = Field(35, ge=16, le=80)
    retire_age: int = Field(63, ge=17, le=90)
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
    res["transfer_note"] = config.TRANSFER_NOTE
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
    f = DIST / path
    if path and f.is_file():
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
