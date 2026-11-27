"""
Generate the evidence pack into evidence/ — never typed by hand (brief §5).

Run:  python scripts/make_evidence.py

Computes E1–E5 and E8 for the team's strategy B1 (pfe.data.rulelab.strategy_pack -> pfe.core.evidence) on the
train + validation months — the test period stays closed until the team opens it (config.TEST_OPENED,
DECISIONS.md). Every configuration it evaluates (look-back 12/24/36 with Ledoit–Wolf, 24 with the sample
covariance; train and validation) is APPENDED to trials.csv, as the brief requires: run it only when the
inputs or the rule changed. Then writes evidence/computed.json, evidence/rule_lab.json (the exact dict the
Rule Lab shows, pfe.data.rulelab.build_rule_lab) and one CSV per E-block.
"""

import argparse
import datetime as dt
import json

import pandas as pd

from pfe import config
from pfe.core.evidence import finite
from pfe.data import enpf, trials
from pfe.data.rulelab import COMPUTED, RULE_LAB_JSON, build_rule_lab, strategy_pack


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--no-trials", action="store_true", help="do not append to trials.csv (rebuild files only)")
    args = p.parse_args()
    config.EVIDENCE_DIR.mkdir(exist_ok=True)
    frame, *_ = enpf.build_monthly_dataset()
    pack = strategy_pack(frame)
    COMPUTED.write_text(json.dumps(finite(pack["blocks"]), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {COMPUTED.relative_to(config.ROOT)}  (window {pack['window']['start']} – {pack['window']['end']})")
    if not args.no_trials:
        today = dt.date.today().isoformat()
        for row in pack["trials"]:
            trials.append_trial({"date": today, **row})
        print(f"appended {len(pack['trials'])} trial(s) to {config.TRIALS_PATH.name}")
    payload = build_rule_lab()
    RULE_LAB_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {RULE_LAB_JSON.relative_to(config.ROOT)}  (status: {payload['status']})")
    for key, block in payload["evidence"].items():
        if block["status"] != "ok":
            continue
        flat = {k: v for k, v in block.items() if k not in ("title", "status")}
        out = config.EVIDENCE_DIR / f"{key.lower()}.csv"
        (pd.DataFrame(flat["windows"]) if key == "E4" else pd.json_normalize(flat)).to_csv(out, index=False)
        print(f"wrote {out.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
