"""
pfe/data/validate.py — DATA LAYER: strict checks of official monthly series after parsing.

A failed check raises DataValidationError with a message that says which file and which
months are wrong. Nothing is "fixed" here: a problem stops the load so it can be logged
in DATA.md instead of silently changing the numbers.
"""

import pandas as pd


class DataValidationError(ValueError):
    pass


def missing_months(s: pd.Series) -> list[str]:
    """Months between the first and the last month of a monthly series that have no value."""
    full = pd.period_range(s.index[0], s.index[-1], freq="M")
    return [str(p) for p in full.difference(s.index)]


def check_monthly(s: pd.Series, name: str, lo: float, hi: float, min_rows: int = 12,
                  allow_gaps: bool = False) -> pd.Series:
    """
    Check a monthly series: PeriodIndex with monthly frequency, sorted, no duplicates,
    no NaN, every value inside [lo, hi], and (unless allow_gaps) no missing months between
    the first and the last. With allow_gaps=True a missing month is not an error: the caller
    reports it (missing_months) and the analysis window drops it, as in GA1.
    Returns the series unchanged.
    """
    if not isinstance(s.index, pd.PeriodIndex) or s.index.freqstr not in ("M", "ME"):
        raise DataValidationError(f"{name}: index must be monthly periods")
    if len(s) < min_rows:
        raise DataValidationError(f"{name}: only {len(s)} months parsed (expected at least {min_rows}); "
                                  "has the file layout changed?")
    if s.index.has_duplicates:
        raise DataValidationError(f"{name}: duplicated months {sorted(set(map(str, s.index[s.index.duplicated()])))}")
    if not s.index.is_monotonic_increasing:
        raise DataValidationError(f"{name}: months are not sorted")
    gaps = missing_months(s)
    if gaps and not allow_gaps:
        raise DataValidationError(f"{name}: missing months {gaps}")
    if s.isna().any():
        raise DataValidationError(f"{name}: empty values in {[str(p) for p in s.index[s.isna()]]}")
    bad = s[(s < lo) | (s > hi)]
    if not bad.empty:
        raise DataValidationError(f"{name}: values outside [{lo}, {hi}]: "
                                  f"{ {str(k): float(v) for k, v in bad.items()} }")
    return s


# Plausible ranges (wide on purpose: they catch a wrong column or unit, not unusual months)
CPI_INDEX_RANGE = (90.0, 115.0)        # CPI, previous month = 100
DEPOSIT_RATE_RANGE = (0.0, 40.0)       # % per year

# ENPF daily unit values (after the placeholder is dropped)
UV_RANGE = (50.0, 100_000.0)           # KZT per unit; the series start near 100 (ENPF 1998) or ~900 (IPMs 2021)
UV_MIN_ROWS = 120                      # ~4 months of daily values; the shortest manager (Tansar) has 178
UV_MAX_GAP_DAYS = 10                   # ENPF publishes every calendar day; the largest real gap is 7 days
UV_MAX_AGE_DAYS = 120                  # on refresh: the last value may lag ~1.5 months, never 4
UV_REVISION_TOL = 1e-4                 # on refresh: an already published value may change by at most 0.01%


def check_unit_values(s: pd.Series, name: str) -> pd.Series:
    """
    Check one daily ENPF unit value series: enough rows, sorted unique dates, no gap longer than
    UV_MAX_GAP_DAYS, every value inside UV_RANGE, and a value on the 1st of every month between the
    first and the last month (the monthly series is built from those values).
    Returns the series unchanged.
    """
    if len(s) < UV_MIN_ROWS:
        raise DataValidationError(f"{name}: only {len(s)} daily values (expected at least {UV_MIN_ROWS}); "
                                  "truncated answer or wrong portfolio id?")
    if s.index.has_duplicates or not s.index.is_monotonic_increasing:
        raise DataValidationError(f"{name}: dates are duplicated or not sorted")
    if s.isna().any():
        raise DataValidationError(f"{name}: empty values")
    bad = s[(s < UV_RANGE[0]) | (s > UV_RANGE[1])]
    if not bad.empty:
        raise DataValidationError(f"{name}: unit values outside {UV_RANGE}: first at {bad.index[0].date()} = {bad.iloc[0]}")
    gap = int(s.index.to_series().diff().dt.days.max())
    if gap > UV_MAX_GAP_DAYS:
        raise DataValidationError(f"{name}: a gap of {gap} days between published values")
    firsts = s.index[s.index.day == 1].to_period("M")
    months = pd.period_range(s.index[0].to_period("M"), s.index[-1].to_period("M"), freq="M")[1:]
    lost = [str(p) for p in months.difference(firsts)]
    if lost:
        raise DataValidationError(f"{name}: no value on the 1st day of {lost}")
    return s


def check_fresh_and_consistent(new: pd.Series, old: pd.Series | None, name: str, today: pd.Timestamp) -> None:
    """
    Refresh-only checks of a newly downloaded ENPF series:
      * the last value is not older than UV_MAX_AGE_DAYS (a stale or frozen answer);
      * against the snapshot it replaces (if any): the same first date, no shorter history,
        and the values on the dates both cover differ by at most UV_REVISION_TOL —
        catches a truncated answer and an id that now points to another portfolio.
    """
    age = (today.normalize() - new.index[-1]).days
    if age > UV_MAX_AGE_DAYS:
        raise DataValidationError(f"{name}: the last value is {age} days old ({new.index[-1].date()})")
    if old is None:
        return
    if new.index[0] != old.index[0]:
        raise DataValidationError(f"{name}: history now starts {new.index[0].date()}, the snapshot starts "
                                  f"{old.index[0].date()} — another portfolio behind this id?")
    if new.index[-1] < old.index[-1]:
        raise DataValidationError(f"{name}: history now ends {new.index[-1].date()}, earlier than the "
                                  f"snapshot ({old.index[-1].date()}) — truncated answer?")
    common = new.index.intersection(old.index)
    rel = ((new[common] - old[common]).abs() / old[common]).max()
    if rel > UV_REVISION_TOL:
        raise DataValidationError(f"{name}: already published values changed by up to {rel:.4%} "
                                  "— another portfolio behind this id, or a revision to check by hand")
