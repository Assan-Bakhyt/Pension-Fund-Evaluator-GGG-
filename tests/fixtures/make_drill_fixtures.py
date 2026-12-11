"""
Generate the SYNTHETIC drill rehearsal files in tests/fixtures/ (labelled: every file starts with a # SYNTHETIC line).
Random walks with fixed seeds — not market data. Run: python tests/fixtures/make_drill_fixtures.py

  drill_single.csv           one monthly series, ISO dates, comma separator (overlaps the ENPF snapshot)
  drill_panel_semicolon.csv  three monthly series, dd.mm.yyyy dates, ; separator, decimal comma
  drill_broken.csv           one WEEKLY series with planted problems: unsorted rows, an identical and a
                             conflicting duplicate date, a negative price, an unreadable date, a missing value
"""

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
HEAD = "# SYNTHETIC TEST DATA (tests/fixtures/make_drill_fixtures.py) - not market prices\n"


def walk(n, mu, sd, seed, start=100.0):
    r = np.random.default_rng(seed).normal(mu, sd, n)
    return start * np.cumprod(1 + r)


def main():
    months = pd.period_range("2021-01", "2026-08", freq="M").to_timestamp(how="end").normalize()
    single = pd.DataFrame({"Date": months.strftime("%Y-%m-%d"), "Close": walk(len(months), 0.009, 0.035, 1).round(4)})
    (HERE / "drill_single.csv").write_text(HEAD + single.to_csv(index=False), encoding="utf-8")

    m2 = pd.period_range("2019-01", "2025-12", freq="M").to_timestamp(how="end").normalize()
    panel = {"Дата": m2.strftime("%d.%m.%Y")}
    for name, mu, sd, seed in (("Bonds", 0.006, 0.012, 2), ("Equity", 0.010, 0.045, 3), ("Gold", 0.007, 0.030, 4)):
        panel[name] = [f"{v:.4f}".replace(".", ",") for v in walk(len(m2), mu, sd, seed)]
    (HERE / "drill_panel_semicolon.csv").write_text(HEAD + pd.DataFrame(panel).to_csv(index=False, sep=";"),
                                                     encoding="utf-8")

    weeks = pd.date_range("2021-01-08", "2025-12-26", freq="W-FRI")
    px = walk(len(weeks), 0.002, 0.015, 5).round(3)
    rows = [f"{d:%Y-%m-%d},{p}" for d, p in zip(weeks, px)]
    rows[10], rows[11] = rows[11], rows[10]                    # unsorted
    rows.insert(30, rows[30])                                  # identical duplicate
    rows.insert(60, f"{weeks[59]:%Y-%m-%d},{px[59] * 1.01:.3f}")  # conflicting duplicate
    rows[90] = f"{weeks[89]:%Y-%m-%d},-1"                      # negative price
    rows[120] = "2023-13-45,101.5"                             # unreadable date
    rows[150] = f"{weeks[149]:%Y-%m-%d},"                      # missing value
    (HERE / "drill_broken.csv").write_text(HEAD + "date,price\n" + "\n".join(rows) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
