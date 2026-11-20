"""
pfe/core/rule.py — THE RULE (RULE_CARD.md R3–R5). Written by the team: RED item in the brief.

Until the team writes `signal`, the whole Rule Lab reports "rule not defined" instead of numbers.
Contract the engine relies on (pfe.core.backtest):
  * input: monthly data known at the close of month t (levels / returns up to and including t);
  * output: a Series indexed by month, value in [0, 1] = share held in the "in" asset in month t+1;
  * it must use only information up to t — the canary test (tests/test_canary.py) checks the engine,
    the team's own canary explanation is RED.
"""

import pandas as pd

RULE_DEFINED = False          # the team sets True when R3–R5 are implemented and frozen


class RuleNotDefined(RuntimeError):
    """Raised while RULE_CARD.md R3–R5 are not implemented by the team."""


def signal(frame: pd.DataFrame, param) -> pd.Series:
    """RULE_CARD.md R3 — signal at the close of each month t. To be written by the team."""
    raise RuleNotDefined("The rule (RULE_CARD.md R3–R5) is not defined yet — written by the team (RED).")
