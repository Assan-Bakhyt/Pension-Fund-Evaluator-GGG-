"""
Known-answer tests for the strategy B1 (pfe.core.strategy): Product Card "Course concepts used" — weights sum to
100%, portfolio variance by hand from a small covariance matrix, non-negative weights, the inflation constraint —
plus Ledoit–Wolf against a loop implementation of the paper's formulas, one-way turnover, weight drift, Do Nothing,
and a look-ahead canary. SYNTHETIC data unless marked.
"""

import math

import numpy as np
import pandas as pd
import pytest

from pfe import config
from pfe.core import evidence, strategy as st

IDX = pd.period_range("2020-01", periods=60, freq="M")
RNG = np.random.default_rng(11)


def frame(cols=("A", "B", "C")):
    """SYNTHETIC monthly returns: a common factor plus noise."""
    common = RNG.normal(0.006, 0.01, len(IDX))
    return pd.DataFrame({k: common + RNG.normal(0.002 * i, 0.004 * (i + 1), len(IDX)) for i, k in enumerate(cols)}, index=IDX)


PI = pd.Series(0.004, index=IDX)        # SYNTHETIC constant inflation 0.4% a month


# --- portfolio variance and minimum variance (Week 4, Weeks 7–9) ---

def test_portfolio_volatility_by_hand():
    cov = np.array([[0.0004, 0.0001, 0.0], [0.0001, 0.0009, 0.0002], [0.0, 0.0002, 0.0016]])
    w = [0.5, 0.3, 0.2]
    # by hand: 0.25·0.0004 + 0.09·0.0009 + 0.04·0.0016 + 2·(0.5·0.3·0.0001 + 0.3·0.2·0.0002) = 0.000299
    assert st.portfolio_vol(w, cov) == pytest.approx(math.sqrt(0.000299) * math.sqrt(12))


def test_two_fund_minimum_variance_closed_form():
    s1, s2, s12 = 0.02 ** 2, 0.03 ** 2, 0.3 * 0.02 * 0.03
    w = st.min_variance(np.array([[s1, s12], [s12, s2]]))
    assert w[0] == pytest.approx((s2 - s12) / (s1 + s2 - 2 * s12))
    assert w.sum() == pytest.approx(1.0)


def test_weights_are_non_negative_and_sum_to_one():
    for _ in range(20):
        a = RNG.normal(size=(30, 4))
        cov = a.T @ a / 30
        w = st.min_variance(cov, RNG.normal(0, 0.01, 4), floor=-1.0)
        assert w is not None and (w >= 0).all() and w.sum() == pytest.approx(1.0)


def test_negative_correlation_hits_the_no_short_bound():
    """Without the w ≥ 0 bound the optimum would short fund 1; with it, everything goes to fund 0."""
    cov = np.array([[0.0001, 0.00015], [0.00015, 0.0009]])        # ρ = 0.5, σ0 = 1%, σ1 = 3%
    assert st.min_variance(cov).tolist() == pytest.approx([1.0, 0.0])


def test_inflation_constraint_moves_the_minimum_variance_portfolio():
    cov = np.diag([0.0001, 0.0004])                               # uncorrelated, variances 1 : 4
    mu = np.array([-0.01, 0.01])                                  # real means −1% and +1% a month
    gmv = st.min_variance(cov)
    assert gmv.tolist() == pytest.approx([0.8, 0.2])              # 1/σ² weights; real mean −0.6% < 0
    w = st.min_variance(cov, mu, 0.0)
    assert w.tolist() == pytest.approx([0.5, 0.5])                # smallest variance with μᵀw = 0
    assert float(mu @ w) == pytest.approx(0.0, abs=1e-12)


def test_no_feasible_split_returns_none():
    assert st.min_variance(np.diag([0.0001, 0.0004]), np.array([-0.01, -0.02]), 0.0) is None


# --- Ledoit & Wolf (2004), constant-correlation target ---

def _lw_loops(x):
    """The paper's estimators written as plain sums (Appendix B), to check the vectorised code."""
    t, n = x.shape
    y = x - x.mean(0)
    s = np.array([[sum(y[k, i] * y[k, j] for k in range(t)) / t for j in range(n)] for i in range(n)])
    r = s / np.sqrt(np.outer(np.diag(s), np.diag(s)))
    rbar = (r.sum() - n) / (n * (n - 1))
    f = np.array([[s[i, i] if i == j else rbar * math.sqrt(s[i, i] * s[j, j]) for j in range(n)] for i in range(n)])
    pi = np.array([[sum((y[k, i] * y[k, j] - s[i, j]) ** 2 for k in range(t)) / t for j in range(n)] for i in range(n)])
    th = lambda i, j: sum((y[k, i] ** 2 - s[i, i]) * (y[k, i] * y[k, j] - s[i, j]) for k in range(t)) / t
    rho = np.trace(pi) + sum(rbar / 2 * (math.sqrt(s[j, j] / s[i, i]) * th(i, j) + math.sqrt(s[i, i] / s[j, j]) * th(j, i))
                             for i in range(n) for j in range(n) if i != j)
    kappa = (pi.sum() - rho) / ((f - s) ** 2).sum()
    d = max(0.0, min(1.0, kappa / t))
    return d * f + (1 - d) * s, d


@pytest.mark.parametrize("t,n", [(24, 4), (60, 5), (400, 3)])
def test_ledoit_wolf_matches_the_paper_formulas(t, n):
    x = RNG.normal(0.005, 0.03, (t, n)) + RNG.normal(0, 0.02, (t, 1))
    got, d = st.ledoit_wolf_cc(x)
    want, d2 = _lw_loops(x)
    assert d == pytest.approx(d2)
    assert np.allclose(got, want, atol=1e-15)
    assert 0 <= d <= 1
    assert np.allclose(np.diag(got), x.var(axis=0))               # the target keeps every variance
    assert np.allclose(got, got.T)


# --- the run: turnover, drift, Do Nothing, look-ahead ---

def test_one_way_turnover_counts_money_moved_once():
    rets = pd.DataFrame({"N": 0.0, "A": 0.0}, index=IDX)
    run = st.simulate(rets, PI, "N", [IDX[30]], "equal", lookback=12, min_history=12)
    f = run["frame"]
    assert f.loc[IDX[31], "turnover"] == pytest.approx(0.5)       # 100% N -> 50/50: half the money moves
    assert f["turnover"].sum() == pytest.approx(0.5)
    assert st.net_returns(f, 0.005).loc[IDX[31]] == pytest.approx(-0.005 * 0.5)


def test_weights_drift_between_transfers():
    rets = pd.DataFrame({"N": 0.0, "A": 0.10}, index=IDX)
    f = st.simulate(rets, PI, "N", [IDX[30]], "equal", 12, 12)["frame"]
    # month 31 held 50/50 and earned 5%; month 32 starts at 0.5/1.05 and 0.55/1.05
    assert f.loc[IDX[31], "gross"] == pytest.approx(0.05)
    assert f.loc[IDX[32], "w_A"] == pytest.approx(0.55 / 1.05)
    assert f.loc[IDX[32], "turnover"] == 0.0


def test_do_nothing_when_no_split_beats_inflation():
    rets = pd.DataFrame({"N": 0.001, "A": 0.002}, index=IDX) + RNG.normal(0, 0.001, (len(IDX), 2))
    high = pd.Series(0.01, index=IDX)                             # 1% a month inflation: every real mean < 0
    run = st.simulate(rets, high, "N", [IDX[30], IDX[42]], "constrained", 24, 24)
    assert not any(d["feasible"] for d in run["decisions"])
    assert run["frame"]["turnover"].sum() == 0.0
    assert (run["frame"]["w_N"] == 1.0).all()                     # the saver keeps 100% in the benchmark


def test_min_history_keeps_young_funds_out():
    rets = frame()
    rets.loc[rets.index < IDX[20], "C"] = np.nan                  # C starts 20 months later
    assert st.eligible(rets, IDX[35], 12, 24) == ["A", "B"]       # 16 months of C < 24
    assert st.eligible(rets, IDX[50], 12, 24) == ["A", "B", "C"]


def test_changing_the_future_does_not_change_past_weights():
    """Canary: returns after the decision month cannot move the weights decided at or before it."""
    rets = frame()
    decisions = [IDX[24], IDX[36]]
    base = st.simulate(rets, PI, "A", decisions, "gmv", 24, 24)
    alt_rets = rets.copy()
    alt_rets.loc[alt_rets.index > IDX[36], :] = -0.3              # a crash only after the second decision
    alt = st.simulate(alt_rets, PI, "A", decisions, "gmv", 24, 24)
    assert base["decisions"] == alt["decisions"]
    keep = base["frame"].index <= IDX[36]
    pd.testing.assert_frame_equal(base["frame"][keep], alt["frame"][keep])


def test_weights_never_earn_their_own_decision_month():
    rets = frame()
    f = st.simulate(rets, PI, "A", [IDX[24]], "equal", 24, 24)["frame"]
    assert f.index[0] == IDX[25]                                  # decided at the close of t, held from t + 1


# --- the test period (E6): opened once, after the freeze ---

def test_the_test_period_was_opened_once():
    assert len(config.TEST_OPENED) == 1                         # GA2 "test once": a second date must be declared
    assert config.TEST_OPENED[0] >= "2026-12-11"                # not before the freeze (DECISIONS #55, #57)


def test_backtests_stop_at_the_end_of_validation_while_the_test_is_closed():
    end = evidence.evaluation_end(config.WINDOWS, [])
    assert str(end) == config.WINDOWS["validation"][1]
    assert evidence.strategy_decisions(config.STRATEGY, end)[-1] < end
    opened = evidence.evaluation_end(config.WINDOWS, ["2026-12-11"])
    assert str(opened) == config.WINDOWS["test"][1]


def test_opening_the_test_adds_a_test_window_and_test_trials():
    """SYNTHETIC: with the test opened, E4 has train, validation, test and all; trial rows include the test sample."""
    rets = frame(("N", "A", "B"))
    rf = pd.Series(0.003, index=IDX)
    windows = {"warmup": ("2020-01", "2021-12"), "train": ("2022-01", "2022-12"),
               "validation": ("2023-01", "2023-06"), "test": ("2023-07", "2024-12")}
    cfg = {**config.STRATEGY, "first_decision": "2021-12", "version": "test"}
    boot = {"block": 6, "draws": 100, "seed": 1, "level": 0.9}
    closed = evidence.strategy_evidence(rets, PI, rf, "N", cfg, windows, [], config.COSTS, boot)
    opened = evidence.strategy_evidence(rets, PI, rf, "N", cfg, windows, ["2026-12-11"], config.COSTS, boot)
    assert [w["window"] for w in closed["blocks"]["E4"]["windows"]] == ["train", "validation", "train+validation"]
    assert [w["window"] for w in opened["blocks"]["E4"]["windows"]] == ["train", "validation", "test", "all"]
    assert {t["sample"] for t in closed["trials"]} == {"train", "validation"}
    assert {t["sample"] for t in opened["trials"]} == {"train", "validation", "test"}
    assert opened["window"]["end"] == "2024-12" and closed["window"]["end"] == "2023-06"
