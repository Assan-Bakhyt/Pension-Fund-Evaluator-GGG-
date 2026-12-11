"""
Forward ledger (Final §3.2, dossier D5): what the FROZEN rule B1 says on the latest data, recorded before the
next month is known.

  python scripts/forward_ledger.py              # dry run: print the row for the current snapshot, write nothing
  python scripts/forward_ledger.py --append     # append it to forward_ledger.csv (only if data_through is new)

Run after every data refresh (scripts/fetch_data.py) and commit the snapshot, evidence and the ledger together.
The row carries the commit hash of the code that produced it ("+dirty" if the working tree had uncommitted
changes: such a row is not reproducible from the commit, so --append refuses it unless --allow-dirty).
The file is append-only: rows are never edited or deleted.
"""

import argparse
import csv
import datetime as dt
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pfe import config  # noqa: E402
from pfe.core import ledger  # noqa: E402


def commit_hash() -> str:
    def git(*a):
        return subprocess.run(["git", *a], cwd=config.ROOT, capture_output=True, text=True, check=True).stdout.strip()
    try:
        head = git("rev-parse", "HEAD")
        dirty = bool(git("status", "--porcelain", "--untracked-files=no"))
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return head + ("+dirty" if dirty else "")


def existing(path: Path) -> list:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def append_row(row: dict, path: Path) -> bool:
    """Append `row` unless a row with the same data_through is already there. True if written."""
    rows = existing(path)
    if any(r["data_through"] == row["data_through"] for r in rows):
        return False
    new_file = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=ledger.HEADER)
        if new_file:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in ledger.HEADER})
    return True


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Forward ledger row for the frozen rule B1")
    p.add_argument("--append", action="store_true", help="write the row (default: dry run)")
    p.add_argument("--allow-dirty", action="store_true", help="append even with uncommitted changes (noted)")
    p.add_argument("--note", default="", help="free text stored with the row")
    p.add_argument("--path", default=str(config.FORWARD_LEDGER_PATH))
    args = p.parse_args(argv)

    from pfe.data import enpf, rulelab
    frame, *_ = enpf.build_monthly_dataset()
    rets, pi, _rf, bench = rulelab.strategy_data(frame)
    row = ledger.entry(rets, pi, bench, rulelab.strategy_cfg(), dt.date.today().isoformat(), commit_hash())
    row["note"] = args.note
    for k in ledger.HEADER:
        print(f"  {k:>16}: {row[k]}")
    path = Path(args.path)
    if not args.append:
        print("\nDry run: nothing written (use --append).")
        return 0
    if row["commit_hash"].endswith("+dirty") and not args.allow_dirty:
        print("\nRefused: uncommitted changes — commit first (or --allow-dirty, and say why in --note).")
        return 1
    if row["commit_hash"] == "unknown" and not args.allow_dirty:
        print("\nRefused: no git commit hash available.")
        return 1
    if append_row(row, path):
        print(f"\nAppended to {path.name}.")
    else:
        print(f"\n{path.name} already has a row for data through {row['data_through']}: nothing written.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
