"""
Canary tests for look-ahead in the backtest ENGINE (pfe.core.backtest) — brief B2, gate G0.
If the canary fails on the submitted core, B2 and B3 are capped at half.

They run on SYNTHETIC data and do not need the team's rule. The team's own canary for the rule,
and the explanation of why it catches a look-ahead, are RED items (written by the team).
"""

import numpy as np
import pandas as pd

from pfe.core import backtest, metrics

N = 240
IDX = pd.period_range("2000-01", periods=N, freq="M")
RNG = np.random.default_rng(7)
R_IN = pd.Series(RNG.normal(0.005, 0.04, N), index=IDX)      # SYNTHETIC_TEST_DATA (random)
R_OUT = pd.Series(0.003, index=IDX)                          # SYNTHETIC constant "cash"


def test_position_is_the_previous_months_signal():
    sig = pd.Series(RNG.integers(0, 2, N).astype(float), index=IDX)
    pos = backtest.position(sig)
    assert pos.index[0] == IDX[1]
    assert (pos.to_numpy() == sig.to_numpy()[:-1]).all()


def test_a_signal_that_sees_the_same_month_does_not_get_a_perfect_result():
    """A signal built from month t's own return would be perfect only if used in month t."""
    peek = (R_IN > R_OUT).astype(float)                       # known only at the close of t
    run = backtest.run(peek, R_IN, R_OUT, c=0.0)
    perfect = np.maximum(R_IN, R_OUT).reindex(run.index)
    sharpe_engine = metrics.sharpe(run["gross"] - R_OUT.reindex(run.index))
    sharpe_perfect = metrics.sharpe(perfect - R_OUT.reindex(run.index))
    assert sharpe_perfect > 1.2                                # a look-ahead would cross the brief's alarm level
    assert sharpe_engine < 1.2                                 # the lagged engine stays below it
    assert sharpe_perfect - sharpe_engine > 1.0


def test_changing_the_future_does_not_change_past_positions():
    sig = (R_IN.rolling(3).mean() > 0).astype(float)          # uses data up to t only
    base = backtest.run(sig, R_IN, R_OUT, c=0.0)
    r2 = R_IN.copy()
    r2.iloc[150:] = -0.5                                       # a crash only from month 150 on
    sig2 = (r2.rolling(3).mean() > 0).astype(float)
    alt = backtest.run(sig2, r2, R_OUT, c=0.0)
    first_changed = IDX[150]
    assert base.loc[base.index < first_changed, "position"].equals(alt.loc[alt.index < first_changed, "position"])
    assert base.loc[base.index < first_changed, "gross"].equals(alt.loc[alt.index < first_changed, "gross"])
