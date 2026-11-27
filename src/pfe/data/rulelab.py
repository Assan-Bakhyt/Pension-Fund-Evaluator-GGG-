"""
pfe/data/rulelab.py — collects the Rule Lab inputs (trials.csv, RULE_CARD.md, RESULT_CARD.md, config,
evidence/computed.json) and calls the ONE core function pfe.core.evidence.rule_lab.

Used by BOTH the API (app.py, /api/rulelab) and scripts/make_evidence.py (evidence/rule_lab.json),
so the product and the evidence table cannot differ (GA2 cap on B4). `strategy_pack` is the one place
that turns the data snapshot into the strategy's evidence — the Strategy page uses the same pack.
"""

import json

from pfe import config
from pfe.core import evidence, views
from pfe.core import rule as rule_module
from pfe.data import cards, registry, trials

COMPUTED = config.EVIDENCE_DIR / "computed.json"     # E1–E5, E8 (scripts/make_evidence.py)
RULE_LAB_JSON = config.EVIDENCE_DIR / "rule_lab.json"
BOOT = {"block": config.BOOTSTRAP_BLOCK, "draws": config.BOOTSTRAP_DRAWS,
        "seed": config.BOOTSTRAP_SEED, "level": config.CONFIDENCE}


def strategy_cfg() -> dict:
    return {**config.STRATEGY, "version": config.RULE["rule_version"]}


def strategy_data(frame) -> tuple:
    """(returns, inflation, risk-free, benchmark key) of the strategy's universe (register minus excluded statuses)."""
    from pfe.data import enpf
    funds = registry.strategy_universe(config.STRATEGY["exclude_status"])
    rets, pi, rf = views.strategy_inputs(frame, funds, enpf.CPI_COL, enpf.RF_COL, config.STRATEGY["data_start"])
    return rets, pi, rf, funds[0]


def strategy_pack(frame) -> dict:
    """Evidence E1–E5, E8 + month-by-month runs, on train + validation while the test period is closed."""
    rets, pi, rf, bench = strategy_data(frame)
    return evidence.strategy_evidence(rets, pi, rf, bench, strategy_cfg(), config.WINDOWS, config.TEST_OPENED,
                                      config.COSTS, BOOT)


def build_rule_lab() -> dict:
    computed = json.loads(COMPUTED.read_text(encoding="utf-8")) if COMPUTED.exists() else None
    return evidence.finite(evidence.rule_lab(
        rule_defined=rule_module.RULE_DEFINED, trials=trials.load_trials(),
        rule_card=cards.read_rule_card(), result_card=cards.read_result_card(),
        windows=config.WINDOWS, test_opened=config.TEST_OPENED, cost_levels=config.COSTS,
        computed=computed))
