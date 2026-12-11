"""
Hand-computed toy test of the rule B1 (GA2 B2): signal -> position -> return, every number by hand.
Written by Claude Code with the instructor's permission (AI_USE.md, 2026-12-11); the same steps with the
arithmetic are in docs/TOY_EXAMPLE.md so they can be redone on paper. SYNTHETIC data.

Two funds: N (ENPF/NBK, the saver starts 100% here) and A. Inflation 0 (real return = nominal return).
Look-back 3 months, one decision at the close of March 2024, weights held from April 2024.

            Jan    Feb    Mar   |  Apr    May
    N      1%     3%     2%     |  1%     0%
    A      4%     0%     5%     |  5%   −10%
"""

import pandas as pd
import pytest

from pfe.core import strategy as st

IDX = pd.period_range("2024-01", periods=5, freq="M")
RETS = pd.DataFrame({"N": [0.01, 0.03, 0.02, 0.01, 0.00], "A": [0.04, 0.00, 0.05, 0.05, -0.10]}, index=IDX)
PI = pd.Series(0.0, index=IDX)
MARCH = pd.Period("2024-03", "M")


def run():
    return st.simulate(RETS, PI, "N", [MARCH], "constrained", lookback=3, min_history=3)


def test_step1_signal_minimum_variance_weights_by_hand():
    """
    Window Jan–Mar. Means: N (1+3+2)/3 = 2%, A (4+0+5)/3 = 3%.
    Deviations: N −1, +1, 0 (in %); A +1, −3, +2.
    Sum of squares / cross products (×10⁻⁴): N·N = 1+1+0 = 2; A·A = 1+9+4 = 14; N·A = −1−3+0 = −4.
    (Dividing all three by T = 3 does not change the weights. With two funds the Ledoit–Wolf
    constant-correlation target equals the sample matrix, so the shrinkage changes nothing.)
    Two-fund minimum variance: w_N = (s_AA − s_NA) / (s_NN + s_AA − 2·s_NA) = (14 + 4) / (2 + 14 + 8) = 18/24 = 0.75.
    Real-return floor: 0.75·2% + 0.25·3% = 2.25% ≥ 0 -> met, so the signal is N 75%, A 25%.
    """
    d = st.target_weights(RETS.loc[:MARCH], PI, "constrained")
    assert d["feasible"]
    assert d["weights"]["N"] == pytest.approx(0.75, abs=1e-12)
    assert d["weights"]["A"] == pytest.approx(0.25, abs=1e-12)


def test_step2_position_starts_the_month_after_the_decision():
    """Decided at the close of March with March's return known; first held in April (never applied to March)."""
    res = run()
    f = res["frame"]
    assert list(f.index.astype(str)) == ["2024-04", "2024-05"]
    assert res["decisions"][0]["decision"] == "2024-03" and res["decisions"][0]["effective"] == "2024-04"
    assert (f.loc["2024-04", "w_N"], f.loc["2024-04", "w_A"]) == pytest.approx((0.75, 0.25))


def test_step3_turnover_and_cost_in_april():
    """
    From 100% N to 75/25: one-way turnover = ½·(|0.75 − 1| + |0.25 − 0|) = ½·0.5 = 0.25 (a quarter of the money moves).
    April gross = 0.75·1% + 0.25·5% = 0.75% + 1.25% = 2%.
    Net at a cost of 0.5% per unit of turnover = 2% − 0.5%·0.25 = 2% − 0.125% = 1.875%.
    """
    f = run()["frame"]
    apr = pd.Period("2024-04", "M")
    assert f.loc[apr, "turnover"] == pytest.approx(0.25, abs=1e-12)
    assert f.loc[apr, "gross"] == pytest.approx(0.02, abs=1e-12)
    assert st.net_returns(f, 0.005).loc[apr] == pytest.approx(0.01875, abs=1e-12)


def test_step4_weights_drift_and_may_return():
    """
    After April each fund's money grew by its own return: N 75 -> 75·1.01 = 75.75; A 25 -> 25·1.05 = 26.25;
    total 102. Weights held in May: N 75.75/102 = 0.742647…, A 26.25/102 = 0.257353… (no new transfer, no cost).
    May: N 75.75·1.00 = 75.75; A 26.25·0.90 = 23.625; total 99.375 -> May return = 99.375/102 − 1 = −2.5735…%.
    Growth of 100 over April–May: 99.375 (gross). 100% N instead: 100·1.01·1.00 = 101.
    """
    f = run()["frame"]
    may = pd.Period("2024-05", "M")
    assert f.loc[may, "w_N"] == pytest.approx(75.75 / 102, abs=1e-12)
    assert f.loc[may, "w_A"] == pytest.approx(26.25 / 102, abs=1e-12)
    assert f.loc[may, "turnover"] == 0.0
    assert f.loc[may, "gross"] == pytest.approx(99.375 / 102 - 1, abs=1e-12)
    assert 100 * (1 + f["gross"]).prod() == pytest.approx(99.375, abs=1e-9)


def test_step5_do_nothing_when_no_split_keeps_its_real_return():
    """
    Same months with inflation 4% a month: real means N (1.01/1.04 + 1.03/1.04 + 1.02/1.04)/3 − 1 = 1.02/1.04 − 1 < 0
    and A 1.03/1.04 − 1 < 0, so every mix has a negative real mean -> no feasible split -> Do Nothing:
    the saver stays 100% in N, no transfer, April return = N's 1%.
    """
    hot = pd.Series(0.04, index=IDX)
    res = st.simulate(RETS, hot, "N", [MARCH], "constrained", lookback=3, min_history=3)
    assert res["decisions"][0]["feasible"] is False and res["decisions"][0]["executed"] is False
    f = res["frame"]
    assert f["turnover"].sum() == 0.0 and (f["w_N"] == 1.0).all()
    assert f.loc[pd.Period("2024-04", "M"), "gross"] == pytest.approx(0.01, abs=1e-12)
