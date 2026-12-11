"""
Tests for the Fresh Series Drill core (pfe.core.drill): the frozen rule B1 on a series it has never seen.
SYNTHETIC data throughout.
"""

import numpy as np
import pandas as pd
import pytest

from pfe import config
from pfe.core import drill, evidence, strategy as st

CFG = {**config.STRATEGY, "version": "test"}
BOOT = {"block": 6, "draws": 200, "seed": config.BOOTSTRAP_SEED, "level": config.CONFIDENCE}
IDX = pd.period_range("2019-01", periods=60, freq="M")


def returns(mean_a=0.004, mean_b=0.006, seed=7, idx=IDX):
    """SYNTHETIC: a calm benchmark and two noisier series."""
    rng = np.random.default_rng(seed)
    return pd.DataFrame({"NBRK": rng.normal(0.007, 0.004, len(idx)),
                         "A": rng.normal(mean_a, 0.02, len(idx)),
                         "B": rng.normal(mean_b, 0.03, len(idx))}, index=idx)


def inputs(rets, pi_month=0.004, rf_month=0.006):
    s = lambda v: pd.Series(v, index=rets.index)                     # noqa: E731
    return s(pi_month), s(rf_month)


def test_plan_relative_windows():
    p = drill.plan(IDX, 24)
    assert p["warmup"] == ("2019-01", "2020-12") and p["evaluation"] == ("2021-01", "2023-12")
    assert p["first_decision"] == "2020-12" and p["evaluated_months"] == 36
    assert [w for _, w in p["subwindows"]] == [("2021-01", "2021-12"), ("2022-01", "2022-12"),
                                               ("2023-01", "2023-12"), ("2021-01", "2023-12")]


def test_too_short_series_is_data_missing():
    with pytest.raises(drill.DrillDataMissing, match="20 aligned"):
        drill.plan(IDX[:20], 24)


def test_assemble_keeps_only_the_files_months_with_every_input():
    rets = returns()
    series, bench = rets[["A", "B"]].iloc[10:], rets["NBRK"]
    pi, rf = inputs(rets)
    pi = pi.drop(IDX[15])                                                # one month without inflation
    got, gpi, grf, rep = drill.assemble(series, bench, "NBRK", pi, rf)
    assert list(got.columns) == ["NBRK", "A", "B"]
    assert got.index[0] == IDX[10] and got.index[-1] == IDX[-1] and IDX[15] not in got.index
    assert rep["dropped"] == {"inflation": [str(IDX[15])]} and rep["months"] == 49
    assert gpi.index.equals(got.index) and grf.index.equals(got.index)


def test_constant_monthly_is_geometric():
    got = drill.constant_monthly(12.0, IDX[:3])
    assert got.tolist() == pytest.approx([1.12 ** (1 / 12) - 1] * 3)


def test_negative_real_means_give_do_nothing():
    rets = returns(mean_a=-0.01, mean_b=-0.01)
    rets["NBRK"] = -0.002                                                # every real mean < 0 (inflation 0.4%)
    pi, rf = inputs(rets)
    res = drill.run(rets, pi, rf, "NBRK", CFG, config.COSTS, BOOT, "2026-12-11")
    assert all(not d["feasible"] for d in res["runs"]["strategy"]["decisions"])
    assert not res["today"]["feasible"] and res["today"]["weights"] == {"NBRK": 1.0, "A": 0.0, "B": 0.0}
    held = res["runs"]["strategy"]["frame"]
    assert (held["w_NBRK"] == 1.0).all()


def test_drill_weights_equal_the_frozen_rule_called_directly():
    rets = returns(mean_a=0.012, mean_b=0.015)
    pi, rf = inputs(rets)
    res = drill.run(rets, pi, rf, "NBRK", CFG, config.COSTS, BOOT, "2026-12-11")
    for d in res["runs"]["strategy"]["decisions"]:
        t = pd.Period(d["decision"], "M")
        window = rets.loc[rets.index <= t].tail(CFG["lookback"])
        direct = st.target_weights(window, pi, "constrained", CFG["covariance"], CFG["real_floor"])
        assert d["feasible"] == direct["feasible"]
        if direct["feasible"]:
            assert d["weights"] == pytest.approx(direct["weights"], abs=1e-12)
            assert sum(d["weights"].values()) == pytest.approx(1.0, abs=1e-12)
            assert min(d["weights"].values()) >= -1e-12


def test_one_window_for_rule_and_benchmark_and_trials_marked_test():
    rets = returns(mean_a=0.012, mean_b=0.015)
    pi, rf = inputs(rets)
    res = drill.run(rets, pi, rf, "NBRK", CFG, config.COSTS, BOOT, "2026-12-11")
    assert (res["window"]["start"], res["window"]["end"]) == res["plan"]["evaluation"]
    assert res["blocks"]["E6"] == {"windows": {"warmup": ["2019-01", "2020-12"], "test": ["2021-01", "2023-12"]},
                                   "test_opened": ["2026-12-11"]}
    assert res["trials"] and {r["sample"] for r in res["trials"]} == {"test"}


def test_cash_benchmark_earns_the_risk_free_rate():
    rets = returns()[["A", "B"]]
    pi, rf = inputs(rets)
    cash = rf.rename(drill.CASH)
    got, gpi, grf, _ = drill.assemble(rets, cash, drill.CASH, pi, rf)
    res = drill.run(got, gpi, grf, drill.CASH, CFG, config.COSTS, BOOT, "2026-12-11")
    bench = res["runs"]["benchmark"]["frame"]["gross"]
    assert bench.to_numpy() == pytest.approx(rf.reindex(bench.index).to_numpy(), abs=1e-15)
    # riskless Do Nothing: Sharpe 0/0 is reported as undefined, never as "zero outside the interval"
    assert res["blocks"]["E2"]["point"] is None and res["blocks"]["E2"]["zero_inside"] is None
    assert any("riskless cash" in w for w in res["warnings"])


def test_canary_changing_the_future_does_not_change_past_decisions():
    rets = returns(mean_a=0.012, mean_b=0.015)
    pi, rf = inputs(rets)
    cut = IDX[47]                                                        # decisions up to here use months ≤ cut
    future = rets.copy()
    future.loc[future.index > cut] = np.random.default_rng(99).normal(-0.05, 0.1, (int((IDX > cut).sum()), 3))
    a = drill.run(rets, pi, rf, "NBRK", CFG, config.COSTS, BOOT, "2026-12-11")["runs"]["strategy"]
    b = drill.run(future, pi, rf, "NBRK", CFG, config.COSTS, BOOT, "2026-12-11")["runs"]["strategy"]
    past = [(x, y) for x, y in zip(a["decisions"], b["decisions"]) if pd.Period(x["decision"], "M") <= cut]
    assert past and all(x == y for x, y in past)
    wa = a["frame"].loc[a["frame"].index <= cut].filter(like="w_")
    wb = b["frame"].loc[b["frame"].index <= cut].filter(like="w_")
    pd.testing.assert_frame_equal(wa, wb)


def test_main_evidence_is_unchanged_by_the_drill_parameters():
    """strategy_evidence with default sub-windows/trial samples = the GA2 call (main series unaffected)."""
    rets = returns(mean_a=0.012, mean_b=0.015)
    pi, rf = inputs(rets)
    windows = {"warmup": ("2019-01", "2020-12"), "train": ("2021-01", "2021-12"),
               "validation": ("2022-01", "2022-12"), "test": ("2023-01", "2023-12")}
    cfg = {**CFG, "first_decision": "2020-12"}
    a = evidence.strategy_evidence(rets, pi, rf, "NBRK", cfg, windows, [], config.COSTS, BOOT)
    b = evidence.strategy_evidence(rets, pi, rf, "NBRK", cfg, windows, [], config.COSTS, BOOT,
                                   subwindows=[("train", windows["train"]), ("validation", windows["validation"]),
                                               ("train+validation", ("2021-01", "2022-12"))],
                                   trial_samples=("train", "validation"))
    assert a["blocks"]["E4"] == b["blocks"]["E4"] and a["trials"] == b["trials"]


def test_a_short_file_is_refused_for_being_short(tmp_path):
    """The run names the real reason (too few months), not a missing input it looked for afterwards."""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("run_drill", Path(__file__).resolve().parents[1] / "scripts" / "run_drill.py")
    rd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rd)
    idx = pd.period_range("2025-01", periods=21, freq="M")
    series = pd.DataFrame({"X": 0.01}, index=idx)
    args = rd.parse_args(["x.csv"])
    with pytest.raises(drill.DrillDataMissing, match="21 monthly returns") as e:
        rd.choose_inputs(args, series, None)
    assert e.value.series == "returns"
