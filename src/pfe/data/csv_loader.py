"""
pfe/data/csv_loader.py — DATA LAYER: load an unfamiliar price CSV (Final: Fresh Series Drill).

The rule and its parameters stay frozen; only the input path and documented
settings change. Data problems found while loading are returned as a log
(shown in the product and written to evidence/), never fixed silently.
"""

from pathlib import Path

import pandas as pd


def load_price_csv(path: Path, date_col: str, price_col: str, freq: str = "M") -> tuple[pd.Series, list[str]]:
    """
    Return (price series with a PeriodIndex of `freq`, list of data problems found).
    To be written: parse dates, sort, drop duplicates, report gaps / non-positive prices /
    missing values, take the LAST observation of each period (not the 1st-of-month ENPF convention).
    """
    raise NotImplementedError
