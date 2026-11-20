"""
pfe/data/trials.py — DATA LAYER: the trial ledger trials.csv (brief §8.2).
One line per configuration looked at. Lines are only ever appended, never deleted.
"""

import csv
from pathlib import Path

import pandas as pd

from pfe import config

HEADER = ["date", "config_id", "rule_version", "param", "window_start", "window_end",
          "sharpe", "cagr", "mdd", "sample", "comment"]
SAMPLES = {"train", "validation", "test"}


def load_trials(path: Path = config.TRIALS_PATH) -> pd.DataFrame:
    """Read the ledger (empty DataFrame with the right columns if it has no rows yet)."""
    if not Path(path).exists():
        return pd.DataFrame(columns=HEADER)
    return pd.read_csv(path)


def append_trial(row: dict, path: Path = config.TRIALS_PATH) -> None:
    """Append one run to the ledger. Every run that produces a Sharpe must call this."""
    if row.get("sample") not in SAMPLES:
        raise ValueError(f"sample must be one of {sorted(SAMPLES)}")
    missing = set(HEADER) - set(row)
    if missing:
        raise ValueError(f"trial row is missing {sorted(missing)}")
    new_file = not Path(path).exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=HEADER)
        if new_file:
            w.writeheader()
        w.writerow({k: row[k] for k in HEADER})
