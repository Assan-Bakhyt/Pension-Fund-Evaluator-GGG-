"""
Canary and known-answer checks on the drill file itself (Final F5: "run the pipeline and tests").

`python scripts/run_drill.py NEW.csv --with-tests` sets PFE_DRILL_SETTINGS to the run's settings.json, so these
tests load the same file with the same documented settings. Without it they use the SYNTHETIC fixture
tests/fixtures/drill_panel_semicolon.csv (";", decimal comma, dd.mm.yyyy) with Bonds as the Do Nothing holding,
a constant 4% risk-free rate and 3% inflation (no snapshot needed).
"""

import importlib.util
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pfe import config
from pfe.core import drill, strategy as st
from pfe.data import csv_loader

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "drill_panel_semicolon.csv"


def _run_drill_module():
    spec = importlib.util.spec_from_file_location("run_drill", ROOT / "scripts" / "run_drill.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _argv(settings: dict) -> list:
    """The command-line flags of the drill run, rebuilt from its settings.json."""
    ld, rq = settings["loader"], settings["requested"]
    argv = [settings["input"]]
    for flag, value in (("--date-col", ld.get("date_col")), ("--date-format", ld.get("date_format")),
                        ("--benchmark", rq.get("benchmark")), ("--cpi-csv", rq.get("cpi_csv")),
                        ("--inflation-annual", rq.get("inflation_annual")), ("--rf-annual", rq.get("rf_annual"))):
        if value is not None:
            argv += [flag, str(value)]
    for col in ld.get("price_cols") or []:
        argv += ["--price-col", col]
    if ld.get("first_is_previous_month_end"):
        argv.append("--first-is-previous-month-end")
    return argv


@pytest.fixture(scope="module")
def case():
    path = os.environ.get("PFE_DRILL_SETTINGS")
    rd = _run_drill_module()
    if path:
        settings = json.loads(Path(path).read_text(encoding="utf-8"))
        args = rd.parse_args(_argv(settings))
        snap = rd.snapshot()
    else:
        args = rd.parse_args([str(FIXTURE), "--benchmark", "Bonds", "--rf-annual", "4", "--inflation-annual", "3"])
        snap = None
    loaded = csv_loader.load_price_csv(args.csv, args.date_col, args.price_col, args.date_format,
                                       args.first_is_previous_month_end)
    series = csv_loader.monthly_returns(loaded.levels)
    inp = rd.choose_inputs(args, series, snap)
    rets, pi, rf, _ = drill.assemble(inp["universe"], inp["bench"], inp["bench_name"], inp["pi"], inp["rf"])
    return {"loaded": loaded, "series": series, "rets": rets, "pi": pi, "rf": rf, "bench": inp["bench_name"],
            "fixture": not path}


def decisions(rets):
    p = drill.plan(rets.index, config.STRATEGY["lookback"], config.DRILL["min_evaluated"])
    return st.decision_months(p["first_decision"], rets.index[-1] - 1, config.STRATEGY["rebalance_every"])


def run(rets, pi, bench):
    c = config.STRATEGY
    return st.simulate(rets, pi, bench, decisions(rets), "constrained", c["lookback"], c["min_history"],
                       c["covariance"], c["execution_delay"], c["real_floor"])


def test_returns_are_level_over_previous_level(case):
    lv, r = case["loaded"].levels, case["series"]
    full = lv.reindex(r.index.union(lv.index))
    for col in r.columns:
        for m in r.index:
            a, b = full[col].get(m - 1), full[col].get(m)
            if pd.notna(a) and pd.notna(b):
                assert r.loc[m, col] == pytest.approx(b / a - 1, abs=1e-12)
            else:
                assert pd.isna(r.loc[m, col])


def test_fixture_levels_match_an_independent_read(case):
    if not case["fixture"]:
        pytest.skip("independent read only for the known fixture format")
    raw = pd.read_csv(FIXTURE, comment="#", sep=";", decimal=",")
    raw["m"] = pd.to_datetime(raw["Дата"], format="%d.%m.%Y").dt.to_period("M")
    last = raw.sort_values("m").groupby("m")[["Bonds", "Equity", "Gold"]].last()
    assert case["loaded"].levels[last.columns].to_numpy() == pytest.approx(last.to_numpy(), abs=1e-12)


def test_weights_are_long_only_and_sum_to_one(case):
    res = run(case["rets"], case["pi"], case["bench"])
    for d in res["decisions"]:
        if d["feasible"]:
            w = np.array(list(d["weights"].values()))
            assert w.sum() == pytest.approx(1.0, abs=1e-9) and w.min() >= -1e-9
    held = res["frame"].filter(like="w_")
    assert held.sum(axis=1).to_numpy() == pytest.approx(1.0, abs=1e-9)


def test_canary_future_months_cannot_change_past_decisions(case):
    rets, pi = case["rets"], case["pi"]
    ds = decisions(rets)
    if len(ds) < 2:
        pytest.skip("one decision only: nothing before the cut to compare")
    if case["fixture"]:                                       # the fixture must exercise a real (moving) decision
        assert any(d["feasible"] and max(d["weights"].values()) < 1 for d in run(rets, pi, case["bench"])["decisions"])
    cut = ds[-2]
    noisy = rets.copy()
    later = noisy.index > cut
    noisy.loc[later] = np.random.default_rng(1).normal(0.0, 0.2, (int(later.sum()), rets.shape[1]))
    a, b = run(rets, pi, case["bench"]), run(noisy, pi, case["bench"])
    past = lambda r: [d for d in r["decisions"] if pd.Period(d["decision"], "M") <= cut]   # noqa: E731
    assert past(a) == past(b)
    keep = a["frame"].index <= cut
    pd.testing.assert_frame_equal(a["frame"].loc[keep].filter(like="w_"), b["frame"].loc[keep].filter(like="w_"))
