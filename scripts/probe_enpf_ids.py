"""
Scan portfolio ids on the ENPF endpoint getUEById and match them to our managers.
Run:  python scripts/probe_enpf_ids.py [--first 1 --last 20]

The API answer has no portfolio names (only dataDate / dataValue), so each series is
identified by a fingerprint: the date of its first real value and its 12-month return
01.12.2024 -> 01.12.2025, compared with the official figures recorded in DATA.md §5.
Nothing is saved to data/raw/: this script only prints; copy confirmed ids to config.ENPF_IDS.
"""

import argparse

import pandas as pd
import requests

from pfe import config
from pfe.data.enpf import drop_placeholder

# Official 12-month returns 01.12.2024 -> 01.12.2025 (ENPF reports, DATA.md §5)
# and first real value dates (DATA.md §1).
REFERENCE = {
    "NBRK":    {"ret_2025": 0.0969, "start": "1998"},
    "ALATAU":  {"ret_2025": 0.1111, "start": "2021-03-12"},
    "BCC":     {"ret_2025": 0.1013, "start": "2021-03-12"},
    "HGM":     {"ret_2025": 0.1050, "start": "2021-03-12"},
    "HF":      {"ret_2025": 0.0945, "start": "2022-12-15"},
    "CENTRAS": {"ret_2025": 0.1572, "start": "2021-03-30"},
    "TANSAR":  {"ret_2025": None,   "start": "2026-04-07"},
}


def fetch(i: int) -> pd.Series | None:
    resp = requests.get(config.ENPF_API_URL, params={"id": i}, timeout=30)
    resp.raise_for_status()
    rec = resp.json()
    if not rec:
        return None
    df = pd.DataFrame(rec)
    s = df.set_index(pd.to_datetime(df["dataDate"]))["dataValue"].astype(float).sort_index()
    return drop_placeholder(s[~s.index.duplicated()])[0]


def match(s: pd.Series):
    a, b = pd.Timestamp("2024-12-01"), pd.Timestamp("2025-12-01")
    ret = s[b] / s[a] - 1 if a in s.index and b in s.index else None
    start = s.index[0].date().isoformat()
    for key, ref in REFERENCE.items():
        if not start.startswith(ref["start"]):
            continue
        if ref["ret_2025"] is None or (ret is not None and round(ret, 4) == ref["ret_2025"]):
            return key, ret, start
    return None, ret, start


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--first", type=int, default=1)
    p.add_argument("--last", type=int, default=20)
    args = p.parse_args()

    found = {}
    print(f"{'id':>3}  {'rows':>6}  {'first real':<11} {'last':<11} {'12m Dec-24..Dec-25':>19}  match")
    for i in range(args.first, args.last + 1):
        s = fetch(i)
        if s is None:
            print(f"{i:>3}  empty")
            continue
        key, ret, start = match(s)
        ret_txt = f"{ret:.2%}" if ret is not None else "n/a"
        print(f"{i:>3}  {len(s):>6}  {start:<11} {s.index[-1].date()!s:<11} {ret_txt:>19}  {key or '?'}")
        if key:
            found[key] = i

    print("\nMatched:", found)
    for key, i in config.ENPF_IDS.items():
        if key in found and found[key] != i:
            print(f"WARNING: config.ENPF_IDS[{key!r}] = {i}, scan says {found[key]}")
    missing = [k for k in REFERENCE if k not in found]
    if missing:
        print(f"Not found in ids {args.first}–{args.last}: {missing}")


if __name__ == "__main__":
    main()
