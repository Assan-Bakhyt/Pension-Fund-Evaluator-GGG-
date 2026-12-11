"""
pfe/data/cards.py — DATA LAYER: read RULE_CARD.md and RESULT_CARD.md as written by the team.

Nothing is invented: a field that still holds only the template text is returned as empty, and the
screen shows "not written yet". R3–R5, R8, the verdict and the limits are RED items (team only).
"""

import re
from pathlib import Path

from pfe import config

RULE_CARD = config.ROOT / "RULE_CARD.md"                    # B1, the original research rule (Rule Lab, GA2)
ADVISOR_RULE_CARD = config.ROOT / "RULE_CARD_ADVISOR.md"    # B1 — Updated Rule Card: the Strategy tab (Advisor)
RESULT_CARD = config.ROOT / "RESULT_CARD.md"
RED_FIELDS = {"R3", "R4", "R5", "R8"}


def read_rule_card(path: Path = RULE_CARD) -> dict:
    """{"R1": {"title": "Question", "text": "...", "red": bool}, ...} — text "" while not written."""
    fields, current = {}, None
    if not path.exists():
        return {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*(R[1-8])\.\s*(.*)$", line)
        if m:
            current = m.group(1)
            fields[current] = {"title": m.group(2).strip(), "lines": [], "red": current in RED_FIELDS}
        elif current and line.strip() and not line.startswith("#"):
            fields[current]["lines"].append(line.rstrip())
    return {k: {"title": v["title"], "text": "\n".join(v["lines"]).strip(), "red": v["red"]} for k, v in fields.items()}


def read_result_card(path: Path = RESULT_CARD) -> dict:
    """{"written": bool, "lines": [...]} — not written while the template placeholders "…" remain."""
    if not path.exists():
        return {"written": False, "lines": []}
    lines = [l.rstrip() for l in path.read_text(encoding="utf-8").splitlines()
             if l.strip() and not l.startswith("#") and not l.startswith("Template") and not l.lstrip().startswith("<!--")]
    written = bool(lines) and not any("…" in l for l in lines)
    return {"written": written, "lines": lines if written else []}
