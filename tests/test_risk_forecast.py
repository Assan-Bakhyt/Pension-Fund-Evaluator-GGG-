"""Known-answer tests for the risk, inference and forecast modules (instructor feedback F4, F5). SYNTHETIC data."""

import json

import numpy as np
import pandas as pd
import pytest

from pfe.core import forecast as fc
from pfe.core import inference, metrics

IDX = pd.period_range("2020-01", periods=6, freq="M")


def test_recovery_months():
    r = pd.Series([0.10, -0.20, 0.25, 0.01], index=IDX[:4])      # 110 -> 88 -> 110 -> 111.1
    assert metrics.recovery_months(r) == 1
    assert metrics.recovery_months(pd.Series([0.01, 0.02], index=IDX[:2])) == 0


def test_var_and_worst_month():
    r = pd.Series(np.linspace(-0.05, 0.05, 21), index=pd.period_range("2020-01", periods=21, freq="M"))
    assert metrics.historical_var(r, 0.05) == pytest.approx(-0.045)      # linear quantile at 5%
    assert metrics.worst_month(r) == pytest.approx(-0.05)


def test_holm_adjustment():
    adj = inference.holm({"a": 0.01, "b": 0.04, "c": 0.03})
    assert adj == pytest.approx({"a": 0.03, "c": 0.06, "b": 0.06})


def test_expected_max_sharpe_grows_with_trials():
    assert inference.expected_max_sharpe(1, 0.5) == 0
    assert 0 < inference.expected_max_sharpe(10, 0.5) < inference.expected_max_sharpe(100, 0.5)


def test_bootstrap_is_reproducible():
    rng = np.random.default_rng(1)
    idx = pd.period_range("2020-01", periods=60, freq="M")
    r, b = pd.Series(rng.normal(0.01, 0.03, 60), index=idx), pd.Series(rng.normal(0.008, 0.02, 60), index=idx)
    f = pd.Series(0.004, index=idx)
    a1 = inference.m2_interval(r, b, f, 6, 500, 42)
    a2 = inference.m2_interval(r, b, f, 6, 500, 42)
    assert a1 == a2 and a1["lo"] <= a1["point"] <= a1["hi"]


# --- forecast ---

HIST = pd.DataFrame({"r_mgr": np.full(24, 0.01), "r_enpf": np.full(24, 0.01), "infl": np.zeros(24)},
                    index=pd.period_range("2020-01", periods=24, freq="M"))


def test_forecast_zero_volatility_equals_the_closed_form():
    res = fc.scenario(1_000_000, 100_000, 0.10, 40, 45, 0.5, HIST, paths=50, seed=1, block=6)
    expected = fc.closed_form_future_value(1_000_000, 10_000, 0.01, 60)
    for opt in res["options"].values():
        assert opt["final_nominal"]["p50"] == pytest.approx(expected)
        assert opt["final_nominal"]["p5"] == pytest.approx(expected)


def test_forecast_breakdown_balance_plus_contributions_plus_growth():
    """Zero volatility: investment growth = closed-form value − today's balance − contributions paid (F5)."""
    res = fc.scenario(1_000_000, 100_000, 0.10, 40, 45, 0.5, HIST, paths=50, seed=1, block=6)
    expected = fc.closed_form_future_value(1_000_000, 10_000, 0.01, 60) - 1_000_000 - 60 * 10_000
    for opt in res["options"].values():
        assert opt["growth_nominal_median"] == pytest.approx(expected)
        assert opt["growth_real_median"] == pytest.approx(expected)      # zero inflation: real = nominal


def test_forecast_contributions_are_counted_once():
    hist = HIST.assign(r_mgr=0.0, r_enpf=0.0)
    res = fc.scenario(0, 100_000, 0.10, 40, 41, 0.0, hist, paths=10, seed=1, block=6)
    assert res["options"]["enpf_only"]["final_nominal"]["p50"] == pytest.approx(12 * 10_000)
    assert res["options"]["enpf_only"]["contributions_nominal_median"] == pytest.approx(12 * 10_000)


def test_forecast_same_seed_same_result():
    rng = np.random.default_rng(3)
    hist = pd.DataFrame({"r_mgr": rng.normal(0.008, 0.02, 60), "r_enpf": rng.normal(0.007, 0.015, 60),
                         "infl": rng.normal(0.006, 0.003, 60)}, index=pd.period_range("2020-01", periods=60, freq="M"))
    a = fc.scenario(2e6, 3e5, 0.1, 30, 60, 0.5, hist, paths=500, seed=9, block=12)
    b = fc.scenario(2e6, 3e5, 0.1, 30, 60, 0.5, hist, paths=500, seed=9, block=12)
    assert json.dumps(a) == json.dumps(b)
    assert a["options"]["with_manager"]["final_real"]["p5"] < a["options"]["with_manager"]["final_real"]["p95"]


# --- base rate: monthly average of a step function ---

def test_base_rate_monthly_average(tmp_path):
    from pfe.data import enpf
    p = tmp_path / "br.json"
    p.write_text(json.dumps([{"effectiveDate": "2023-12-15", "rate": 10.0},
                             {"effectiveDate": "2024-02-16", "rate": 13.0}]), encoding="utf-8")
    s = enpf.parse_base_rate(p, pd.Period("2024-03", "M"), min_rows=1)
    assert list(s.index.astype(str)) == ["2024-01", "2024-02", "2024-03"]
    # February 2024 has 29 days: 15 days at 10%, 14 days at 13%
    assert s[pd.Period("2024-01", "M")] == pytest.approx(10.0)
    assert s[pd.Period("2024-02", "M")] == pytest.approx((15 * 10 + 14 * 13) / 29)
    assert s[pd.Period("2024-03", "M")] == pytest.approx(13.0)
