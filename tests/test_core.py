"""
Known-answer tests for src/pfe/core/metrics.py (GA1 core), rebuilt on 2026-11-18 after the
original tests/test_core.py was lost.

All inputs are SYNTHETIC_TEST_DATA (tests/synthetic_data.py) — made-up numbers, not market data.
Expected values were computed independently of pfe (exact fractions, formulas written out
separately) and are recomputed step by step with Excel formulas in annex/ga1_hand_verification.xlsx.

HAND-CHECK tests (marked "HAND" below) are short enough to do on paper. The GA1 brief asks for
at least 3 tests whose expected values the TEAM calculated by hand and shows in the annex:
the team must redo those calculations themselves before relying on them.
"""

import math

import pandas as pd
import pytest

from pfe.core import metrics
from synthetic_data import EXPECTED as E
from synthetic_data import SYNTHETIC_TEST_DATA as D

TOL = 1e-6          # agreement required: 6 decimal places


def S(key):
    """A synthetic series on consecutive months (the core expects a monthly PeriodIndex or any index)."""
    vals = D[key]
    return pd.Series(vals, index=pd.period_range("2000-01", periods=len(vals), freq="M"), name=key)


# ---------------------------------------------------------------------
# Returns and growth
# ---------------------------------------------------------------------

def test_returns_from_levels():
    """HAND: levels 100 -> 110 -> 104.5 -> 106.59 give returns +10%, -5%, +2%."""
    levels = pd.Series([100, 110, 104.5, 106.59])
    assert list(metrics.returns(levels)) == pytest.approx([0.10, -0.05, 0.02], abs=TOL)


def test_cumulative_return_hand():
    """HAND: 1.10 * 0.95 * 1.02 - 1 = 0.0659."""
    assert metrics.cumulative_return(S("hand_3m")) == pytest.approx(E["cumulative_hand_3m"], abs=TOL)


def test_cagr_twelve_months_of_one_percent():
    """6 months of +1% -> annualised (1.01^6)^(12/6) - 1 = 1.01^12 - 1."""
    assert metrics.cagr(S("flat_1pct_6m")) == pytest.approx(E["cagr_flat_1pct_6m"], abs=TOL)


def test_cagr_three_months():
    """HAND: (1.0659)^(12/3) - 1."""
    assert metrics.cagr(S("hand_3m")) == pytest.approx(E["cagr_hand_3m"], abs=TOL)


def test_cagr_equals_cumulative_over_exactly_12_months():
    assert metrics.cagr(S("r_12m")) == pytest.approx(E["cagr_r_12m"], abs=TOL)
    assert metrics.cagr(S("r_12m")) == pytest.approx(metrics.cumulative_return(S("r_12m")), abs=1e-12)


# ---------------------------------------------------------------------
# Risk
# ---------------------------------------------------------------------

def test_annual_volatility_sample_sd_times_sqrt12():
    """Sample SD (n - 1, Excel STDEV.S) of the 12 monthly returns, times sqrt(12)."""
    r = S("r_12m")
    assert metrics.sample_sd(r) == pytest.approx(E["sample_sd_r_12m"], abs=TOL)
    assert metrics.annual_vol(r) == pytest.approx(E["annual_vol_r_12m"], abs=TOL)


def test_max_drawdown_hand():
    """HAND: peak 110 after month 1, trough 88 after month 2 -> 88 / 110 - 1 = -20%."""
    assert metrics.max_drawdown(S("drawdown_5m")) == pytest.approx(E["mdd_drawdown_5m"], abs=TOL)


def test_max_drawdown_counts_the_start_as_a_peak():
    """A fall in the very first month is a drawdown from the starting value: 90 / 100 - 1 = -10%."""
    assert metrics.max_drawdown(S("drawdown_from_start")) == pytest.approx(E["mdd_drawdown_from_start"], abs=TOL)


def test_recovery_needed_after_a_loss():
    """After -50% you need +100% to get back: 0.5 / (1 - 0.5)."""
    assert metrics.recovery_needed(-0.5) == pytest.approx(1.0, abs=TOL)


# ---------------------------------------------------------------------
# Risk-adjusted return
# ---------------------------------------------------------------------

def test_sharpe_ratio():
    """mean(r - rf) / SD(r - rf) * sqrt(12), rf = 0.5% a month."""
    x = metrics.excess(S("r_12m"), S("rf_12m"))
    assert metrics.sharpe(x) == pytest.approx(E["sharpe_r_12m"], abs=TOL)


def test_sharpe_standard_error_lo():
    """Lo (2002), annual SR = 0.5, n = 60 months: sqrt(12) * sqrt((1 + (0.5/sqrt(12))^2 / 2) / 60)."""
    assert metrics.sharpe_se(0.5, 60) == pytest.approx(E["sharpe_se_sr05_n60"], abs=TOL)


def test_sortino_ratio():
    """mean(x) * 12 / (sqrt(sum(min(x, 0)^2) / n) * sqrt(12)), x = r - rf."""
    x = metrics.excess(S("r_12m"), S("rf_12m"))
    assert metrics.sortino(x) == pytest.approx(E["sortino_r_12m"], abs=TOL)


def test_m2_alpha_vs_benchmark():
    """M² alpha = Sharpe(r) * sigma_b + 12 * mean(rf) - 12 * mean(b), sigma_b = annual SD of b's excess returns."""
    m2 = metrics.m_squared(S("r_12m"), S("b_12m"), S("rf_12m"))
    assert m2 == pytest.approx(E["m2_alpha_r_vs_b"], abs=TOL)


def test_m2_level_is_alpha_plus_benchmark_return():
    """M² as a return level = Sharpe(r) * sigma_b + 12 * mean(rf) = M² alpha + 12 * mean(b)."""
    r, b, rf = S("r_12m"), S("b_12m"), S("rf_12m")
    level = metrics.m_squared(r, b, rf) + b.mean() * metrics.MONTHS_PER_YEAR
    assert level == pytest.approx(E["m2_level_r_vs_b"], abs=TOL)


def test_m2_of_benchmark_against_itself_is_zero():
    """Built-in check: the benchmark has M² = 0 against itself."""
    b, rf = S("b_12m"), S("rf_12m")
    assert metrics.m_squared(b, b, rf) == pytest.approx(0.0, abs=1e-12)


# ---------------------------------------------------------------------
# Inflation and the risk-free rate
# ---------------------------------------------------------------------

def test_real_return_exact_not_approximate():
    """(1 + 2%) / (1 + 1%) - 1 = 0.990099...%, not 2% - 1% = 1%."""
    real = metrics.real_returns(pd.Series([0.02]), pd.Series([0.01])).iloc[0]
    assert real == pytest.approx(E["real_return_2pct_1pct"], abs=TOL)
    assert abs(real - 0.01) > TOL


def test_monthly_rf_is_geometric():
    """12% a year -> 1.12^(1/12) - 1 a month (not 12% / 12 = 1%)."""
    m = metrics.monthly_rf(pd.Series([12.0])).iloc[0]
    assert m == pytest.approx(E["monthly_rf_12pct"], abs=TOL)
    assert (1 + m) ** 12 == pytest.approx(1.12, abs=1e-12)


def test_inflation_from_cpi_index():
    """CPI 100.7 (previous month = 100) -> 0.7% inflation in the month."""
    assert metrics.inflation(pd.Series([100.7])).iloc[0] == pytest.approx(0.007, abs=TOL)
    assert math.isclose(metrics.inflation(pd.Series([100.0])).iloc[0], 0.0)
