"""
Generate the evidence pack into evidence/ — never typed by hand (brief §5).

Run:  python scripts/make_evidence.py

Writes evidence/rule_lab.json with exactly the dict the Rule Lab shows (pfe.data.rulelab.build_rule_lab,
the same function behind /api/rulelab), plus one CSV per E-block that has numbers.

While the rule is not defined (pfe/core/rule.py, RULE_CARD.md R3–R5 — RED, the team), E1–E5 and E8 are
reported as "awaiting rule"; E6 (windows) and E7 (trial ledger) are already real. When the team defines
the rule, this script is where E1–E5/E8 are computed with pfe.core.evidence (and each run appends a
line to trials.csv via pfe.data.trials.append_trial) and saved to evidence/computed.json.
"""

import json

import pandas as pd

from pfe import config
from pfe.core import rule as rule_module
from pfe.data.rulelab import RULE_LAB_JSON, build_rule_lab


def main():
    config.EVIDENCE_DIR.mkdir(exist_ok=True)
    if rule_module.RULE_DEFINED:
        raise SystemExit("The rule is marked as defined: add the E1–E5/E8 computation here "
                         "(pfe.core.evidence e1_… e8_…) before generating evidence.")
    payload = build_rule_lab()
    RULE_LAB_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {RULE_LAB_JSON.relative_to(config.ROOT)}  (status: {payload['status']})")
    for key, block in payload["evidence"].items():
        if block["status"] != "ok":
            continue
        flat = {k: v for k, v in block.items() if k not in ("title", "status")}
        out = config.EVIDENCE_DIR / f"{key.lower()}.csv"
        pd.json_normalize(flat).to_csv(out, index=False)
        print(f"wrote {out.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
