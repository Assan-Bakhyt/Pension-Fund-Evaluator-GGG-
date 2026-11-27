"""
pfe/core/rule.py — THE RULE: the team's strategy B1, "Inflation-Aware Minimum Variance Pension Allocation under
Regulatory Constraints". The fields R1–R8 are written by the team (RULE_CARD.md, from
docs/brief/B1 — Rule Card- Investment Strategy.pdf; R3–R5 and R8 are RED). This module only states the
contract; the computation is pfe.core.strategy.

Contract the engine relies on (pfe.core.strategy.simulate):
  * input: monthly returns and inflation known at the close of the decision month t (the previous
    `lookback` months, t included);
  * output: target weights per fund, ≥ 0, summing to 1 — or "no feasible split" (Do Nothing);
  * the weights earn returns from month t + 1 + execution_delay, never in month t itself
    (tests/test_strategy.py checks that changing future returns does not change past weights).
"""

import pandas as pd

from pfe.core import strategy

RULE_DEFINED = True           # B1 implemented; the team freezes it with the tag freeze-w13 (gate G2)


class RuleNotDefined(RuntimeError):
    """Kept for compatibility: raised by code paths that need a rule when none is defined."""


def weights(window: pd.DataFrame, pi: pd.Series, cfg: dict) -> dict:
    """RULE_CARD.md R3–R4 — target weights from one look-back window (rows = months, columns = funds allowed)."""
    return strategy.target_weights(window, pi, "constrained", cfg["covariance"], cfg["real_floor"])
