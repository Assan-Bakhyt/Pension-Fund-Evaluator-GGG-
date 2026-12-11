"""
pfe/core/drill.py — CORE LAYER: the frozen rule B1 on a series it has never seen (Final F5, dossier D4).

Nothing about the rule changes (RULE_CARD.md, config.STRATEGY): the same pfe.core.strategy.simulate and
target_weights, the same look-back, minimum history, Ledoit–Wolf covariance, real-return floor, Do Nothing,
annual re-assessment, costs and bootstrap, and the same evidence function (pfe.core.evidence.strategy_evidence).
Only two things come from the new file, both documented settings (docs/METHODS.md §Drill, DECISIONS):
  * the universe: the file's series plus the "Do Nothing" holding (the benchmark the saver starts from) —
    a column of the file, ENPF/NBK from the snapshot, or cash earning the risk-free rate (GA2 brief B2);
  * the dates: warm-up = the first `lookback` monthly returns; every later month is evaluated once. No parameter
    is fitted on the drill series, so the whole evaluated window is out of sample ("test", opened by the run);
    E4 = its three thirds.
Pure functions: pandas in, dicts out.
"""

import pandas as pd

from pfe.core import evidence, metrics, views

CASH = "CASH"
MIN_EVALUATED = 12          # months after the warm-up, at least one annual decision held for a full year


class DrillDataMissing(ValueError):
    """Not enough aligned data to run the rule: status DATA_MISSING (never a silent shortcut)."""

    def __init__(self, series: str, message: str, months=()):
        super().__init__(message)
        self.series, self.months = series, [str(m) for m in months]


def assemble(series: pd.DataFrame, benchmark: pd.Series, benchmark_name: str, pi: pd.Series, rf: pd.Series):
    """
    Monthly returns of the universe (benchmark first, then the file's series) on the months where the benchmark,
    inflation and the risk-free rate all exist. A file series may start later or have gaps: the rule's own
    eligibility check (24 months of history, a full look-back window) decides when it can be held.
    Returns (rets, pi, rf, report) — report lists the months left out and why.
    """
    rets = pd.concat({benchmark_name: benchmark, **{k: series[k] for k in series.columns}}, axis=1).sort_index()
    has = rets[list(series.columns)].notna().any(axis=1)
    if has.any():                        # only the months the file covers (first to last return of any series)
        first, last = has[has].index[0], has[has].index[-1]
        rets = rets.loc[(rets.index >= first) & (rets.index <= last)]
    need = {"benchmark": rets[benchmark_name].notna(), "inflation": rets.index.isin(pi.dropna().index),
            "risk_free": rets.index.isin(rf.dropna().index)}
    keep = need["benchmark"] & need["inflation"] & need["risk_free"]
    dropped = {k: [str(m) for m in rets.index[~v]] for k, v in need.items() if (~v).any()}
    rets = rets.loc[keep]
    report = {"months": len(rets), "first": str(rets.index[0]) if len(rets) else None,
              "last": str(rets.index[-1]) if len(rets) else None, "dropped": dropped,
              "coverage": {k: int(rets[k].notna().sum()) for k in rets.columns}}
    return rets, pi.reindex(rets.index), rf.reindex(rets.index), report


def plan(index: pd.PeriodIndex, lookback: int, min_evaluated: int = MIN_EVALUATED) -> dict:
    """Relative windows: warm-up = the first `lookback` months, evaluation = the rest, E4 = its three thirds."""
    n = len(index)
    if n < lookback + min_evaluated:
        raise DrillDataMissing("returns", f"{n} aligned monthly returns: the frozen rule needs {lookback} for the "
                                          f"warm-up and at least {min_evaluated} to evaluate ({lookback + min_evaluated})")
    warm, ev = index[:lookback], index[lookback:]
    k = len(ev)
    cuts = [0, k // 3, 2 * k // 3, k]
    thirds = [(f"third {i + 1}", (str(ev[a]), str(ev[b - 1]))) for i, (a, b) in enumerate(zip(cuts, cuts[1:])) if b > a]
    return {"warmup": (str(warm[0]), str(warm[-1])), "evaluation": (str(ev[0]), str(ev[-1])),
            "first_decision": str(warm[-1]), "evaluated_months": k, "subwindows": thirds + [("all", (str(ev[0]), str(ev[-1])))]}


def constant_monthly(annual_pct: float, index: pd.PeriodIndex) -> pd.Series:
    """A documented constant annual rate in % (inflation or risk-free) -> monthly (1 + y)^(1/12) − 1 on `index`."""
    return pd.Series(metrics.monthly_rf(pd.Series(float(annual_pct), index=index)), index=index)


def run(rets: pd.DataFrame, pi: pd.Series, rf: pd.Series, benchmark: str, cfg: dict, cost_levels: list,
        boot: dict, opened_on: str, min_evaluated: int = MIN_EVALUATED) -> dict:
    """
    The frozen rule and its benchmarks (100% benchmark, equal weight, GMV) on the drill universe, with the
    evidence blocks E1–E5, E8 on the evaluated window, today's signal, and the trial rows of this run.
    """
    p = plan(rets.index, cfg["lookback"], min_evaluated)
    drill_cfg = {**cfg, "first_decision": p["first_decision"]}
    windows = {"warmup": p["warmup"], "train": p["evaluation"], "validation": p["evaluation"], "test": p["evaluation"]}
    pack = evidence.strategy_evidence(rets, pi, rf, benchmark, drill_cfg, windows, [opened_on], cost_levels, boot,
                                      subwindows=p["subwindows"], trial_samples=("test",))
    today = views.strategy_today(rets, pi, benchmark, list(rets.columns), cfg, 1.0)
    blocks = evidence.finite({**pack["blocks"], "E6": {"windows": {"warmup": p["warmup"], "test": p["evaluation"]},
                                                       "test_opened": [opened_on]}})
    warnings = []
    if blocks["E2"].get("point") is None:      # NaN − x: a portfolio with zero excess-return variance has no Sharpe
        blocks["E2"]["zero_inside"] = None
        warnings.append("Sharpe difference undefined: the rule or the benchmark has zero variance of excess return "
                        "over the risk-free rate (a riskless holding), so its Sharpe ratio is 0/0")
    if benchmark == CASH:
        warnings.append("the Do Nothing holding is riskless cash: minimum variance puts 100% in cash whenever cash "
                        "meets the real-return floor, so the rule can only move when cash fails the floor")
    return {"plan": p, "blocks": blocks, "trials": pack["trials"], "runs": pack["runs"], "window": pack["window"],
            "today": today, "benchmark": benchmark, "warnings": warnings}
