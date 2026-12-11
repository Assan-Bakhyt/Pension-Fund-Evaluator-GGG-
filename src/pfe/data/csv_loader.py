"""
pfe/data/csv_loader.py — DATA LAYER: load an unfamiliar price CSV (Final: Fresh Series Drill, dossier D4).

Input contract (D4, docs/METHODS.md §Drill):
  * one date column and one or more price / unit-value columns (levels, not returns);
  * separator , ; or tab; decimal point . or , ; thousands separators (space, apostrophe, the other mark) removed;
  * dates ISO (2024-01-31, 2024-01, 20240131), dd.mm.yyyy, dd/mm/yyyy or mm/dd/yyyy (ambiguous slashes:
    day first, logged — override with date_format); lines starting with # are comments;
  * any frequency from daily to monthly: the level of month M = the LAST observation dated in calendar month M.
    Quarterly or annual data are refused (the frozen rule is defined on months; nothing is interpolated).

Data problems are never fixed silently: every one is returned in `problems` with the file line and column,
severity error (the value or row is left out), warning (kept, but look at it) or info (what the loader decided).
strict=True raises ValueError at the first error instead (tests, or a run that must stop on bad data).
"""

import csv
import datetime as dt
import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

NA_TOKENS = {"", "na", "n/a", "nan", "null", "none", "-", "—", "#n/a"}
DATE_NAMES = ("date", "дата", "time", "period", "month", "datetime", "timestamp")
SKIP_PRICE_NAMES = ("open", "high", "low", "volume", "vol", "change", "change %", "изм.", "объём", "объем")
DATE_FORMATS = ("%Y-%m-%d", "%Y-%m", "%Y/%m/%d", "%Y%m%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S",
                "%d.%m.%Y", "%d.%m.%y", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%b %d, %Y", "%d %b %Y")
BIG_MOVE = 0.5          # |monthly return| above 50%: warning (split, placeholder, unit change?), value kept


@dataclass
class Loaded:
    """Month-end levels (PeriodIndex, one column per series), the problems found and what the loader decided."""
    levels: pd.DataFrame
    problems: list = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    @property
    def errors(self) -> list:
        return [p for p in self.problems if p["severity"] == "error"]


class _Log:
    def __init__(self, strict: bool):
        self.strict, self.items = strict, []

    def add(self, severity, message, line=None, column=None):
        item = {"severity": severity, "line": line, "column": column, "message": message}
        self.items.append(item)
        if self.strict and severity == "error":
            where = ", ".join(x for x in (f"line {line}" if line else "", f"column {column!r}" if column else "") if x)
            raise ValueError(f"{where}: {message}" if where else message)


def _sniff_sep(header: str) -> str:
    counts = {sep: header.count(sep) for sep in (";", "\t", ",")}
    return max(counts, key=counts.get) if max(counts.values()) else ","


def parse_number(text: str, sep: str):
    """'1 234,56' / '1,234.56' / '1234,56' / '1234.56' -> float; None if empty; ValueError if not a number."""
    s = text.strip().replace(" ", "").replace(" ", "").replace("'", "").replace("_", "")
    if s.lower() in NA_TOKENS:
        return None
    if "," in s and "." in s:                       # the last mark is the decimal one
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        if sep != ";" and re.fullmatch(r"-?\d{1,3}(,\d{3})+", s):
            s = s.replace(",", "")                  # "1,234" / "12,345,678" outside a ;-file: thousands
        else:
            s = s.replace(",", ".")                 # decimal comma ("99,5", or any comma in a ;-file)
    return float(s)


def _date_format(cells: list, forced: str | None, log: _Log) -> str | None:
    if forced:
        return forced
    values = [c.strip() for c in cells if c.strip()]
    fitting = []
    for fmt in DATE_FORMATS:
        try:
            for v in values:
                dt.datetime.strptime(v, fmt)
            fitting.append(fmt)
        except ValueError:
            continue
    if not fitting:
        # pick the format most cells fit; the others are reported line by line
        def hits(fmt):
            n = 0
            for v in values:
                try:
                    dt.datetime.strptime(v, fmt)
                    n += 1
                except ValueError:
                    pass
            return n
        best = max(DATE_FORMATS, key=hits)
        return best if hits(best) else None
    if "%d/%m/%Y" in fitting and "%m/%d/%Y" in fitting:
        log.add("warning", "dates like 03/04/2024 fit both day-first and month-first: read as day-first "
                           "(dd/mm/yyyy); pass date_format='%m/%d/%Y' if the file is US-style")
    return fitting[0]


def _pick_columns(header: list, date_col, price_cols, log: _Log):
    lower = [h.strip().lower() for h in header]
    if date_col is None:
        date_idx = next((i for i, h in enumerate(lower) if h in DATE_NAMES), 0)
    else:
        if date_col not in header:
            raise ValueError(f"date column {date_col!r} not in the file (columns: {header})")
        date_idx = header.index(date_col)
    if price_cols:
        missing = [c for c in price_cols if c not in header]
        if missing:
            raise ValueError(f"price column(s) {missing} not in the file (columns: {header})")
        return date_idx, [header.index(c) for c in price_cols]
    if "adj close" in lower:
        log.add("info", "column 'Adj Close' used (adjusted for dividends and splits)")
        return date_idx, [lower.index("adj close")]
    if "close" in lower:
        log.add("warning", "column 'Close' used: not adjusted for dividends — say so in the result card")
        return date_idx, [lower.index("close")]
    cols = [i for i, h in enumerate(lower) if i != date_idx and h not in SKIP_PRICE_NAMES]
    return date_idx, cols


def frequency(dates: pd.Series) -> str:
    """daily | weekly | monthly | quarterly | annual, from the median gap between consecutive dates."""
    gaps = dates.sort_values().diff().dt.days.dropna()
    if gaps.empty:
        return "unknown"
    g = gaps.median()
    return ("daily" if g <= 4 else "weekly" if g <= 10 else "monthly" if g <= 45
            else "quarterly" if g <= 120 else "annual")


def load_price_csv(path, date_col: str | None = None, price_cols: list | None = None,
                   date_format: str | None = None, first_is_previous_month_end: bool = False,
                   strict: bool = False) -> Loaded:
    """
    Read `path` and return month-end levels + problems (see the module docstring for the input contract).
    first_is_previous_month_end: monthly values dated the 1st are the level at the END of the previous month
    (the ENPF convention) — a documented setting, off by default.
    """
    path = Path(path)
    raw = path.read_bytes()
    log = _Log(strict)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1251")
        log.add("info", "file is not UTF-8: read as Windows-1251")
    lines = text.splitlines()
    numbered = [(i + 1, line) for i, line in enumerate(lines)]
    comments = [n for n, line in numbered if line.lstrip().startswith("#")]
    if comments:
        log.add("info", f"{len(comments)} comment line(s) starting with # skipped (lines {comments[:5]}…)"
                if len(comments) > 5 else f"comment line(s) skipped: lines {comments}")
    body = [(n, line) for n, line in numbered if line.strip() and not line.lstrip().startswith("#")]
    if not body:
        raise ValueError(f"{path.name}: no header and no data")
    head_no, head_line = body[0]
    sep = _sniff_sep(head_line)
    header = [h.strip() for h in next(csv.reader([head_line], delimiter=sep))]
    date_idx, cols = _pick_columns(header, date_col, price_cols, log)
    rows = [(n, next(csv.reader([line], delimiter=sep))) for n, line in body[1:]]
    fmt = _date_format([r[date_idx] if len(r) > date_idx else "" for _, r in rows], date_format, log)
    if fmt is None:
        raise ValueError(f"{path.name}: column {header[date_idx]!r} has no readable dates")

    records = {header[c]: {} for c in cols}       # column -> {date: (value, line)}
    numeric = {header[c]: 0 for c in cols}
    for n, r in rows:
        if len(r) <= date_idx or not r[date_idx].strip():
            log.add("error", "empty date: row left out", n, header[date_idx])
            continue
        try:
            day = dt.datetime.strptime(r[date_idx].strip(), fmt)
        except ValueError:
            log.add("error", f"date {r[date_idx]!r} does not match {fmt}: row left out", n, header[date_idx])
            continue
        for c in cols:
            name = header[c]
            cell = r[c] if len(r) > c else ""
            try:
                v = parse_number(cell, sep)
            except ValueError:
                log.add("error", f"{cell!r} is not a number: value left out", n, name)
                continue
            if v is None:
                log.add("warning", "missing value: left out", n, name)
                continue
            numeric[name] += 1
            if v <= 0:
                log.add("error", f"non-positive price {v}: value left out (a return needs positive levels)", n, name)
                continue
            seen = records[name].get(day)
            if seen is not None:
                if seen[0] == v:
                    log.add("warning", f"duplicate date {day:%Y-%m-%d} (same value as line {seen[1]}): one kept", n, name)
                    continue
                log.add("error", f"duplicate date {day:%Y-%m-%d} with a different value than line {seen[1]} "
                                 f"({seen[0]} vs {v}): the later line kept", n, name)
            records[name][day] = (v, n)

    kept = [name for name in records if numeric[name]]
    dropped = [name for name in records if not numeric[name]]
    if dropped:
        log.add("info", f"column(s) without numbers ignored: {dropped}")
    if not kept:
        raise ValueError(f"{path.name}: no numeric price column")
    series = {name: pd.Series({d: v for d, (v, _) in records[name].items()}, dtype=float).sort_index()
              for name in kept}
    file_dates = pd.to_datetime(pd.Series([d for name in kept for d in records[name]]))
    freq = frequency(pd.Series(sorted(set(file_dates))))
    chrono = [records[kept[0]][d][1] for d in sorted(records[kept[0]])]
    if chrono != sorted(chrono):
        log.add("info", "rows are not in date order: sorted by date")
    log.add("info", f"frequency detected: {freq}")
    if freq in ("quarterly", "annual"):
        log.add("error", f"{freq} data: the frozen rule needs monthly returns (24-month look-back, annual "
                         "re-assessment); months are not interpolated")
        return Loaded(pd.DataFrame(), log.items, {"file": path.name, "frequency": freq})

    levels = {}
    for name, s in series.items():
        idx = s.index
        if first_is_previous_month_end:
            if not (idx.day == 1).all():
                log.add("warning", "first_is_previous_month_end is set but not every date is the 1st", None, name)
            periods = (idx - pd.Timedelta(days=1)).to_period("M")
        else:
            periods = idx.to_period("M")
            if freq == "monthly" and (idx.day == 1).all():
                log.add("info", "every date is the 1st of the month: the value is taken as month M; set "
                                "first_is_previous_month_end if it is the level at the end of month M−1", None, name)
        m = pd.Series(s.to_numpy(), index=periods).groupby(level=0).last()
        full = pd.period_range(m.index.min(), m.index.max(), freq="M")
        gaps = full.difference(m.index)
        if len(gaps):
            log.add("warning", f"{len(gaps)} calendar month(s) without a price: {[str(g) for g in gaps[:12]]}"
                               f"{'…' if len(gaps) > 12 else ''} — no return for them or the month after", None, name)
        levels[name] = m.reindex(full)
    frame = pd.DataFrame(levels)
    rets = monthly_returns(frame)
    for name in rets:
        big = rets[name][rets[name].abs() > BIG_MOVE]
        for month, r in big.items():
            log.add("warning", f"{month}: monthly change {r:+.1%} — split, placeholder or unit change? kept as is",
                    None, name)
    meta = {"file": path.name, "sha256": hashlib.sha256(raw).hexdigest(), "separator": sep, "date_column":
            header[date_idx], "date_format": fmt, "price_columns": kept, "frequency": freq,
            "first_is_previous_month_end": first_is_previous_month_end,
            "first_month": str(frame.index.min()), "last_month": str(frame.index.max()), "rows": len(rows)}
    return Loaded(frame, log.items, meta)


def monthly_returns(levels: pd.DataFrame) -> pd.DataFrame:
    """r_M = level_M / level_{M−1} − 1 on consecutive calendar months only (a gap gives no return, never a
    two-month return). The first month has no return."""
    full = levels.reindex(pd.period_range(levels.index.min(), levels.index.max(), freq="M"))
    return (full / full.shift(1) - 1).iloc[1:]
