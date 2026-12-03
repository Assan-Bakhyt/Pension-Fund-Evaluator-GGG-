"""
The ONLY way to update the raw data snapshot in data/raw/ (the app never downloads anything).

Run:  python scripts/fetch_data.py            download, validate, overwrite data/raw/, print a summary
      python scripts/fetch_data.py --check    no network: just load and summarise the current snapshot
      python scripts/fetch_data.py --only nbk_usd_kzt.json    refresh one raw file, keep the rest

Download is all-or-nothing: if any source fails or any check fails, data/raw/ is not changed.
After a refresh, re-run scripts/make_evidence.py so evidence/ matches the new snapshot,
and commit data/raw/ together with evidence/.
"""

import argparse
import sys

from pfe.data.enpf import MANAGERS, RAW_DIR, RefreshRollbackError, build_monthly_dataset, refresh_raw_data


def summary():
    frame, infos, join = build_monthly_dataset()
    print(f"\n{'Series':<36} {'Rows':>6}  {'From':<11} {'To':<11}  File (pulled on)")
    print("-" * 100)
    for i in infos:
        if i["key"] in MANAGERS:
            print(f"{i['label']:<36} {i['rows']:>6}  {i['first_date']:<11} {i['last_date']:<11}  "
                  f"{i['file']} ({i['pull_date']}), placeholder rows dropped: {i['placeholder_rows_dropped']}")
        else:
            print(f"{i['key']:<36} {i['rows']:>6}  {i['first_month']:<11} {i['last_month']:<11}  "
                  f"{i['file']} ({i['pull_date']})")

    print(f"\nCommon monthly window (all series available): "
          f"{join['common_first_month']} .. {join['common_last_month']} "
          f"({join['common_months']} months)")
    print("\nLast 3 months of the monthly dataset:")
    print(frame.tail(3).round(2).to_string())
    print(f"\nRaw files: {RAW_DIR}\n")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--check", action="store_true", help="do not download; summarise the current snapshot")
    p.add_argument("--only", nargs="+", metavar="FILE",
                   help="refresh only these raw files (e.g. nbk_usd_kzt.json); the rest of data/raw/ is kept")
    args = p.parse_args()

    if not args.check:
        try:
            written = refresh_raw_data(set(args.only) if args.only else None)
        except RefreshRollbackError as e:
            print(f"Refresh FAILED and data/raw/ could NOT be restored automatically: {e}", file=sys.stderr)
            sys.exit(2)
        except Exception as e:
            print(f"Refresh FAILED, data/raw/ left unchanged: {e}", file=sys.stderr)
            sys.exit(1)
        print(f"Updated {len(written)} files in data/raw/:")
        for m in written:
            print(f"  {m['file']:<26} {m['pulled_at']}  {m['url']}")
    summary()


if __name__ == "__main__":
    main()
