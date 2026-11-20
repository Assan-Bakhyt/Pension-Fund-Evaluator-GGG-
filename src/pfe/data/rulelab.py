"""
pfe/data/rulelab.py — collects the Rule Lab inputs (trials.csv, RULE_CARD.md, RESULT_CARD.md, config,
evidence/computed.json) and calls the ONE core function pfe.core.evidence.rule_lab.

Used by BOTH the API (app.py, /api/rulelab) and scripts/make_evidence.py (evidence/rule_lab.json),
so the product and the evidence table cannot differ (GA2 cap on B4).
"""

import json

from pfe import config
from pfe.core import evidence
from pfe.core import rule as rule_module
from pfe.data import cards, trials

COMPUTED = config.EVIDENCE_DIR / "computed.json"     # E1–E5, E8 once the rule exists (make_evidence.py)
RULE_LAB_JSON = config.EVIDENCE_DIR / "rule_lab.json"


def build_rule_lab() -> dict:
    computed = json.loads(COMPUTED.read_text(encoding="utf-8")) if COMPUTED.exists() else None
    return evidence.finite(evidence.rule_lab(
        rule_defined=rule_module.RULE_DEFINED, trials=trials.load_trials(),
        rule_card=cards.read_rule_card(), result_card=cards.read_result_card(),
        windows=config.WINDOWS, test_opened=config.TEST_OPENED, cost_levels=config.COSTS,
        computed=computed))
