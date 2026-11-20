"""Known-answer tests for costs and drawdown in the backtest engine (brief B2). SYNTHETIC data.
Expected values are short enough to check by hand; the team should redo them on paper."""

import pandas as pd
import pytest

from pfe.core import backtest, inference, metrics

IDX = pd.period_range("2020-01", periods=6, freq="M")


def test_costs_are_c_times_position_change():
    pos = pd.Series([1, 1, 0, 0, 1, 0.5], index=IDX, dtype=float)
    cost = backtest.costs(pos, 0.01)
    assert list(cost) == pytest.approx([0, 0, 0.01, 0, 0.01, 0.005])
    assert backtest.n_switches(pos) == 3
    assert backtest.turnover_per_year(pos) == pytest.approx(2.5 / 0.5)     # 2.5 units of change in half a year


def test_cash_earns_the_out_return_and_net_subtracts_costs():
    sig = pd.Series([1, 0, 0, 1, 1, 1], index=IDX, dtype=float)
    r_in = pd.Series([0.10, -0.20, 0.05, 0.02, 0.03, 0.01], index=IDX)
    r_out = pd.Series(0.01, index=IDX)
    run = backtest.run(sig, r_in, r_out, c=0.005)
    # lagged positions: Feb 1, Mar 0, Apr 0, May 1, Jun 1
    assert list(run["position"]) == [1, 0, 0, 1, 1]
    assert list(run["gross"]) == pytest.approx([-0.20, 0.01, 0.01, 0.03, 0.01])
    assert list(run["net"]) == pytest.approx([-0.20, 0.005, 0.01, 0.025, 0.01])


def test_drawdown_of_a_strategy_net_series():
    net = pd.Series([0.10, -0.20, 0.05, 0.10, -0.10], index=IDX[:5])
    assert metrics.max_drawdown(net) == pytest.approx(-0.20)               # 110 -> 88
    assert metrics.recovery_months(net) is None                            # 101.64 < 110: not back yet


def test_break_even_cost():
    g = pd.Series([0.02, 0.01, 0.03, 0.00], index=IDX[:4])
    b = pd.Series([0.01, 0.01, 0.01, 0.01], index=IDX[:4])
    d = pd.Series([0.0, 1.0, 0.0, 1.0], index=IDX[:4])
    # advantages 0.01, 0, 0.02, -0.01 -> mean 0.005; mean |change| 0.5 -> c = 0.005 / 0.5 = 0.01
    assert inference.break_even_cost(g, b, d) == pytest.approx(0.01)
    assert inference.break_even_cost(g, b, d * 0) is None
