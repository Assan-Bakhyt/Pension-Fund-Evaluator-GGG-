"""
pfe/data/enpf.py — DATA LAYER (was data.py in GA1).

Two strictly separated jobs:

  READ (offline, deterministic) — used by the app, the tests and the evidence scripts.
    load_* / build_monthly_dataset() read ONLY the fixed snapshot in data/raw/ and never
    touch the network, so the same files always give the same numbers on screen and in evidence/.

  REFRESH (network) — only through refresh_raw_data(), called by `python scripts/fetch_data.py`.
    Downloads every source into temporary files, parses and validates ALL of them, and only then
    replaces the canonical files in data/raw/. If any download or check fails, data/raw/ is not
    changed at all.

Canonical raw files (kept exactly as downloaded; one file per series, overwritten on refresh,
earlier versions stay in git history). Each has a .meta.json with source URL and pull time:
  enpf_ue_<CODE>.json          ENPF unit values, public API invest.enpf.kz (getUEById)
  stat_cpi.xlsx                stat.gov.kz, CPI, % of previous month, all goods and services, from 2022
  stat_cpisect.xlsx            stat.gov.kz, CPI by main sections, one sheet per year (used for 2021)
  nbk_deposit_rates.xlsx       nationalbank.kz, weighted average rate on new term deposits
                               of individuals in KZT, % per year
Every parsed series is checked by pfe/data/validate.py.

No financial formulas here: returns, real returns, risk and Sharpe are computed in pfe/core/metrics.py.
"""

import json
import os
import shutil
import time
from datetime import date, datetime
from pathlib import Path

import openpyxl
import pandas as pd
import requests

from pfe import config
from pfe.data import registry
from pfe.data.validate import (CPI_INDEX_RANGE, DEPOSIT_RATE_RANGE, DataValidationError, check_fresh_and_consistent,
                               check_monthly, check_unit_values, missing_months)

# Folder for raw data (<project root>/data/raw, set in config.py)
RAW_DIR = config.RAW_DIR

# Column names of the monthly frame built by build_monthly_dataset()
CPI_COL = "cpi_mom_index"
DEPOSIT_COL = "deposit_rate_pct"

# Public API of the ENPF platform invest.enpf.kz (no key required), series requested by id
API_URL = config.ENPF_API_URL

# Every fund in the register (config/ipm_registry.yaml, register order) -> portfolio id the API expects
# (config.ENPF_IDS) and its display name. Names live only in the register.
def _funds() -> dict:
    names = registry.labels()
    keys = [registry.benchmark_key()] + registry.manager_keys()
    missing = [k for k in keys if k not in config.ENPF_IDS]
    if missing:
        raise RuntimeError(f"config.ENPF_IDS has no ENPF portfolio id for {missing} (config/ipm_registry.yaml)")
    return {k: {"api_id": config.ENPF_IDS[k], "label": names[k]} for k in keys}


MANAGERS = _funds()

# Russian month names used in the stat.gov.kz CPI files
RU_MONTHS = {
    "январь": 1, "февраль": 2, "март": 3, "апрель": 4, "май": 5, "июнь": 6,
    "июль": 7, "август": 8, "сентябрь": 9, "октябрь": 10, "ноябрь": 11, "декабрь": 12,
}

# Canonical file names in data/raw/
CPI_FILE = "stat_cpi.xlsx"
CPI_SECTIONS_FILE = "stat_cpisect.xlsx"
DEPOSIT_FILE = "nbk_deposit_rates.xlsx"     # not loaded since GA2 (instructor feedback F1)
BASE_RATE_FILE = "nbk_base_rate.json"
USD_KZT_FILE = "nbk_usd_kzt.xlsx"            # official USD/KZT, every calendar day (NBK archive, Excel export)
USD_KZT_RANGE = (50.0, 5_000.0)              # KZT per 1 USD

# Column of the monthly frame holding the risk-free rate (NBK base rate, % per year)
RF_COL = "base_rate_pct"

# Funds whose portfolio composition is shown (F7): the benchmark and every manager in the register
# (config/ipm_registry.yaml); a manager without saved files is reported as missing, never estimated.
COMPOSITION_KEYS = [config.BENCHMARK] + [k for k in registry.manager_keys() if k not in config.COMPOSITION_NOT_COLLECTED]


def enpf_file(key: str) -> str:
    return f"enpf_ue_{key}.json"


def portfolio_file(key: str) -> str:
    return f"enpf_portfolio_{key}.json"


def currency_file(key: str) -> str:
    return f"enpf_currency_{key}.json"


# =====================================================================
# 0. Snapshot files: paths and metadata
# =====================================================================

def raw_path(name: str) -> Path:
    """Path of a canonical raw file; a clear error if the snapshot is missing."""
    path = RAW_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. The data snapshot is missing: "
                                "run `python scripts/fetch_data.py` once with an internet connection.")
    return path


def meta_path(path: Path) -> Path:
    return path.with_suffix(".meta.json")


def read_meta(path: Path) -> dict:
    m = meta_path(path)
    return json.loads(m.read_text(encoding="utf-8")) if m.exists() else {}


def pull_date(path: Path) -> str:
    """Date the file was downloaded (from its .meta.json), e.g. '2026-11-18'."""
    return str(read_meta(path).get("pulled_at", "unknown"))[:10]


def snapshot_signature() -> tuple:
    """
    (name, size, modification time) of every file in data/raw/. Changes whenever
    scripts/fetch_data.py replaces a file, so the app uses it as its cache key.
    """
    if not RAW_DIR.exists():
        return ()
    return tuple(sorted((p.name, p.stat().st_size, p.stat().st_mtime_ns)
                        for p in RAW_DIR.iterdir() if p.is_file()))


# =====================================================================
# 1. ENPF unit values
# =====================================================================

def parse_raw_file(path: Path) -> pd.Series:
    """Read a raw ENPF JSON file and turn it into a series: date -> unit value."""
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list) or not records:
        raise DataValidationError(f"{path.name}: empty or not a list of records")
    df = pd.DataFrame(records)
    df["date"] = pd.to_datetime(df["dataDate"])
    df["unit_value"] = df["dataValue"].astype(float)
    df = df.drop_duplicates(subset="date").sort_values("date")
    return df.set_index("date")["unit_value"]


def drop_placeholder(s: pd.Series):
    """
    Remove the technical placeholder at the start of a series.

    Data issue: before the first real transfer of money, the API returns 100;
    on the start date the unit value is set equal to the ENPF unit value
    (~899 KZT in March 2021). Without cleaning, this would look like a
    +800% one-day return.

    Rule: if the first value stays flat and then the series jumps by more
    than 2x, everything before that jump is a placeholder and is dropped.
    Returns (cleaned series, number of rows dropped).
    """
    first = s.iloc[0]
    changed = s[s != first]
    if changed.empty:
        return s, 0
    if changed.iloc[0] > 2 * first:
        start = changed.index[0]
        cleaned = s.loc[start:]
        return cleaned, len(s) - len(cleaned)
    return s, 0


def load_unit_values(key: str):
    """Return (daily unit value series, info dict) from the snapshot in data/raw/."""
    path = raw_path(enpf_file(key))
    series, dropped = drop_placeholder(parse_raw_file(path))
    check_unit_values(series, path.name)
    series.name = key
    info = {
        "key": key,
        "label": MANAGERS[key]["label"],
        "source": "ENPF JSC, invest.enpf.kz public API",
        "file": path.name,
        "pull_date": pull_date(path),
        "placeholder_rows_dropped": dropped,
        "first_date": series.index[0].date().isoformat(),
        "last_date": series.index[-1].date().isoformat(),
        "rows": len(series),
    }
    return series, info


def load_all():
    """Load all managers. Returns (dict of daily series, list of info dicts)."""
    series_dict, infos = {}, []
    for key in MANAGERS:
        s, info = load_unit_values(key)
        series_dict[key] = s
        infos.append(info)
    return series_dict, infos


def month_end_levels(daily: pd.Series) -> pd.Series:
    """
    Convert a daily unit value series into one value per month.

    ENPF publishes the unit value for every calendar day; the value on the
    1st day of a month is the value at the END of the previous month
    (e.g. 1 Feb = end of January). This matches how ENPF reports returns
    ("as of 1 September"). Result: PeriodIndex by month, e.g. 2022-01 -> UV on 1 Feb 2022.
    Only re-labelling here, no calculations.
    """
    firsts = daily[daily.index.day == 1]
    out = firsts.copy()
    out.index = (firsts.index - pd.Timedelta(days=1)).to_period("M")
    return out


# =====================================================================
# Excel reading helpers
# =====================================================================

def _read_rows(path: Path, sheet: str | None = None) -> list[list]:
    """All rows of one sheet as lists of values. The workbook is closed at once: in read-only mode
    openpyxl otherwise keeps the file open, and on Windows an open file cannot be replaced on refresh."""
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    try:
        ws = wb[sheet] if sheet else wb.active
        return [list(r) for r in ws.iter_rows(values_only=True)]
    finally:
        wb.close()


def _sheet_names(path: Path) -> list[str]:
    wb = openpyxl.load_workbook(path, read_only=True)
    try:
        return list(wb.sheetnames)
    finally:
        wb.close()


# =====================================================================
# 2. CPI (stat.gov.kz xlsx, never edited)
# =====================================================================

def parse_cpi_main(path: Path) -> pd.Series:
    """
    Main stat.gov.kz CPI table: column 'К предыдущему месяцу' -> 'товары и услуги'
    (all goods and services). Year rows ('2022') followed by month rows ('Январь').
    Returns PeriodIndex month -> index (100.7 = +0.7% vs previous month).
    """
    rows = _read_rows(path)

    # Find the column: header 'К предыдущему месяцу'; its first sub-column is 'товары и услуги'
    col = None
    for r in rows[:10]:
        for j, v in enumerate(r):
            if isinstance(v, str) and v.strip().lower().startswith("к предыдущему месяцу"):
                col = j
                break
        if col is not None:
            break
    if col is None:
        raise DataValidationError(f"Column 'К предыдущему месяцу' not found in {path.name}")

    data, year = {}, None
    for r in rows:
        first = r[0]
        if first is None:
            continue
        text = str(first).strip()
        if text.isdigit() and len(text) == 4:          # a year row, e.g. 2022
            year = int(text)
            continue
        month = RU_MONTHS.get(text.lower())
        # future months are empty -> skipped
        if month and year and r[col] is not None:
            data[pd.Period(year=year, month=month, freq="M")] = float(r[col])
    return pd.Series(data, name=CPI_COL, dtype=float).sort_index()


def parse_cpi_sections(path: Path) -> pd.Series:
    """
    stat.gov.kz 'CPI by main sections' workbook, one sheet per year ('monthly 2021').
    In each sheet: block 'к предыдущему месяцу' -> row 'Товары и услуги', months in columns.
    Data problem (logged in DATA.md): older sheets give the CHANGE in % (0.6 = +0.6%),
    newer sheets give the INDEX (100.6). Values below 50 are read as a change and
    converted to an index (100 + value); the result is rounded to 4 decimals to remove
    float noise stored in the file (1.0999999999999943 -> 101.1).
    """
    data = {}
    for name in _sheet_names(path):
        parts = name.split()
        if len(parts) != 2 or parts[0] != "monthly" or not parts[1].isdigit():
            continue
        year = int(parts[1])
        rows = _read_rows(path, name)
        hdr = next((r for r in rows if any(isinstance(v, str) and v.strip().lower() == "январь" for v in r)), None)
        if hdr is None:
            raise DataValidationError(f"{path.name} / {name}: month header row not found")
        cols = {j: RU_MONTHS[v.strip().lower()] for j, v in enumerate(hdr)
                if isinstance(v, str) and v.strip().lower() in RU_MONTHS}
        blk = next((i for i, r in enumerate(rows)
                    if isinstance(r[0], str) and r[0].strip().lower().startswith("к предыдущему месяцу")), None)
        if blk is None:
            raise DataValidationError(f"{path.name} / {name}: block 'к предыдущему месяцу' not found")
        row = next((rows[i] for i in range(blk + 1, min(blk + 4, len(rows)))
                    if isinstance(rows[i][0], str) and rows[i][0].strip().lower() == "товары и услуги"), None)
        if row is None:
            raise DataValidationError(f"{path.name} / {name}: row 'Товары и услуги' not found")
        for j, m in cols.items():
            v = row[j] if j < len(row) else None
            if v is None:
                continue
            v = float(v)
            data[pd.Period(year=year, month=m, freq="M")] = round(100 + v if v < 50 else v, 4)
    return pd.Series(data, name=CPI_COL, dtype=float).sort_index()


def combine_cpi(main: pd.Series, sect: pd.Series):
    """
    Main table + the months BEFORE it starts taken from the sections table, from January of
    config.NBK_DEPOSITS_FIRST_YEAR. On the months both tables cover, the largest difference is the
    cross-check of the two official files (error if above 0.05). Returns (series, details).
    """
    early = sect[sect.index < main.index[0]]
    overlap = main.index.intersection(sect.index)
    max_diff = float((main[overlap] - sect[overlap]).abs().max()) if len(overlap) else None
    if max_diff is not None and max_diff > 0.05:
        raise DataValidationError(f"The two stat.gov.kz CPI tables disagree by up to {max_diff:.3f} on "
                                  f"{len(overlap)} common months; check the files before using them")
    s = pd.concat([early, main]).rename(CPI_COL)
    s = s[s.index >= pd.Period(year=config.NBK_DEPOSITS_FIRST_YEAR, month=1, freq="M")]
    check_monthly(s, "CPI", *CPI_INDEX_RANGE)
    details = {
        "early_months": [str(p) for p in early.index if p in s.index],
        "tables_overlap_months": len(overlap),
        "tables_overlap_max_diff": max_diff,
    }
    return s, details


def load_cpi():
    """Monthly CPI (index, previous month = 100) from the snapshot. Returns (series, info)."""
    main_path, sect_path = raw_path(CPI_FILE), raw_path(CPI_SECTIONS_FILE)
    s, details = combine_cpi(parse_cpi_main(main_path), parse_cpi_sections(sect_path))
    info = {
        "key": "CPI",
        "label": "Consumer price index, % of previous month, all goods and services",
        "source": "Bureau of National Statistics of Kazakhstan (stat.gov.kz), dynamic tables",
        "file": main_path.name,
        "file_early_months": sect_path.name,
        "pull_date": pull_date(main_path),
        "first_month": str(s.index[0]), "last_month": str(s.index[-1]), "rows": len(s),
        **details,
    }
    return s, info


# =====================================================================
# 3. Deposit rates (nationalbank.kz xlsx, never edited)
# =====================================================================

def parse_deposit_rates(path: Path) -> pd.Series:
    """
    Weighted average interest rate on new term deposits of individuals in KZT
    ('Депозиты физических лиц' -> 'срочные, всего' -> KZT), % per year (14.7 = 14.7%),
    on deposits attracted during that month. Returns PeriodIndex month -> % per year.
    """
    rows = _read_rows(path)

    # Header row with months like ' 01.21', the next row has currencies (KZT / СКВ)
    hdr_i = next((i for i, r in enumerate(rows)
                  if sum(isinstance(v, str) and v.strip()[:2].isdigit() and "." in v for v in r) > 5), None)
    if hdr_i is None:
        raise DataValidationError(f"{path.name}: header row with months 'MM.YY' not found")
    months_row, ccy_row = rows[hdr_i], rows[hdr_i + 1]

    # Month label sits above the KZT column; the next column (СКВ) has no label
    kzt_cols, current = {}, None
    for j, v in enumerate(months_row):
        if isinstance(v, str) and v.strip():
            mm, yy = v.strip().split(".")
            current = pd.Period(year=2000 + int(yy), month=int(mm), freq="M")
        if current is not None and j < len(ccy_row) and ccy_row[j] == "KZT":
            kzt_cols[current] = j

    # Row 'Депозиты физических лиц', then the first 'срочные, всего' below it
    ind_i = next((i for i, r in enumerate(rows)
                  if isinstance(r[0], str) and r[0].strip().lower().startswith("депозиты физических лиц")), None)
    if ind_i is None:
        raise DataValidationError(f"{path.name}: row 'Депозиты физических лиц' not found")
    term_i = next(i for i in range(ind_i, len(rows))
                  if isinstance(rows[i][0], str) and rows[i][0].strip().lower().startswith("срочные"))
    term_row = rows[term_i]

    s = pd.Series({p: term_row[j] for p, j in kzt_cols.items()}, name=DEPOSIT_COL)
    s = pd.to_numeric(s, errors="coerce").dropna().sort_index()   # '-' (no data) -> dropped
    # A month marked '-' by the NBK is a gap, not an error: it is listed in the info and the
    # honesty panel, and the analysis window drops it (as in GA1). Everything else stays strict.
    return check_monthly(s, "Deposit rate", *DEPOSIT_RATE_RANGE, allow_gaps=True)


def load_deposit_rates():
    """Returns (series: PeriodIndex month -> % per year, info) from the snapshot."""
    path = raw_path(DEPOSIT_FILE)
    s = parse_deposit_rates(path)
    info = {
        "key": "DEPOSIT",
        "label": "Weighted average rate on new term deposits of individuals, KZT, % per year",
        "source": "National Bank of Kazakhstan (nationalbank.kz), deposit market statistics",
        "file": path.name,
        "pull_date": pull_date(path),
        "first_month": str(s.index[0]), "last_month": str(s.index[-1]), "rows": len(s),
        "missing_months": missing_months(s),
    }
    return s, info


# =====================================================================
# 3b. NBK base rate (risk-free rate since GA2; data.nationalbank.kz JSON, never edited)
# =====================================================================

def base_rate_decisions(path: Path) -> pd.Series:
    """Raw decisions: effective date -> base rate, % per year (step function)."""
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list) or not records:
        raise DataValidationError(f"{path.name}: empty or not a list of decisions")
    s = pd.Series({pd.Timestamp(r["effectiveDate"]): float(r["rate"]) for r in records}).sort_index()
    if s.index.has_duplicates:
        raise DataValidationError(f"{path.name}: two decisions on the same date")
    return s


def parse_base_rate(path: Path, through: pd.Period, min_rows: int = 12) -> pd.Series:
    """
    Monthly base rate, % per year: for each month, the average of the rate in effect on every
    calendar day of that month (a step function between decisions). Months from the first full
    month after the first decision through `through` (the last complete month of the pull).
    """
    dec = base_rate_decisions(path)
    first = (dec.index[0] + pd.offsets.MonthBegin(1)).to_period("M")
    days = pd.date_range(first.start_time, through.end_time.normalize(), freq="D")
    daily = dec.reindex(dec.index.union(days)).ffill().reindex(days)
    s = daily.groupby(daily.index.to_period("M")).mean().rename(RF_COL)
    return check_monthly(s, "Base rate", *DEPOSIT_RATE_RANGE, min_rows=min_rows)


def load_base_rate():
    """Returns (series: PeriodIndex month -> % per year, info) from the snapshot."""
    path = raw_path(BASE_RATE_FILE)
    pulled = pd.Timestamp(read_meta(path).get("pulled_at", pd.Timestamp.today()))
    s = parse_base_rate(path, (pulled.to_period("M") - 1))
    info = {
        "key": "RF",
        "label": "NBK base rate (risk-free rate), % per year, monthly average of the daily rate",
        "source": "National Bank of Kazakhstan, open data (data.nationalbank.kz), base-rate decisions",
        "file": path.name,
        "pull_date": pull_date(path),
        "first_month": str(s.index[0]), "last_month": str(s.index[-1]), "rows": len(s),
    }
    return s, info


# =====================================================================
# 3b'. Official USD/KZT rate (NBK archive of official rates; Strategy tab, currency stress)
# =====================================================================

def parse_usd_kzt(path: Path) -> pd.Series:
    """
    NBK Excel export (columns Date, USD_quant, USD; one row per calendar day) -> month -> KZT per 1 USD at
    month-end. The rate in effect on the 1st of month M+1 is the rate at the end of month M (as for ENPF
    unit values), so 01.10.2026 -> 2026-09. Checks: header, every calendar day present, values in range.
    """
    rows = _read_rows(path)
    if not rows or tuple(rows[0][:3]) != ("Date", "USD_quant", "USD"):
        raise DataValidationError(f"{path.name}: unexpected header {rows[0] if rows else None}")
    days = pd.Series({pd.Timestamp(datetime.strptime(str(r[0]), "%d.%m.%Y")): float(r[2]) / float(r[1])
                      for r in rows[1:] if r and r[0]}).sort_index()
    if len(days) < 400 or (days.index.to_series().diff().dt.days.fillna(1) != 1).any():
        raise DataValidationError(f"{path.name}: {len(days)} daily rates; every calendar day is expected")
    s = month_end_levels(days).rename("usd_kzt")
    return check_monthly(s, "USD/KZT", *USD_KZT_RANGE, min_rows=24)


def load_usd_kzt():
    """Returns (series: month -> KZT per USD at month-end, info) from the snapshot."""
    path = raw_path(USD_KZT_FILE)
    s = parse_usd_kzt(path)
    info = {
        "key": "USD_KZT", "label": "Official USD/KZT rate at month-end (rate in effect on the 1st of the next month)",
        "source": "National Bank of Kazakhstan, official exchange rates (nationalbank.kz archive)",
        "file": path.name, "pull_date": pull_date(path),
        "first_month": str(s.index[0]), "last_month": str(s.index[-1]), "rows": len(s),
    }
    return s, info


# =====================================================================
# 3c. Portfolio composition (ENPF disclosures, invest.enpf.kz JSON, never edited) — feedback F7
# =====================================================================

def composition_map() -> dict:
    return json.loads(config.COMPOSITION_MAP.read_text(encoding="utf-8"))


def parse_portfolio(path: Path) -> dict:
    """Raw asset-class records -> {date: {raw category: amount KZT}} for every reporting date."""
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list) or not records:
        raise DataValidationError(f"{path.name}: empty portfolio answer")
    out: dict = {}
    for r in records:
        d = out.setdefault(r["dataDate"], {"portfolio": r["t49_24COL"], "amounts": {}})
        d["amounts"][r["t49_03COL"]] = d["amounts"].get(r["t49_03COL"], 0.0) + float(r["t49_06COL"])
    known = composition_map()["map"]
    unknown = sorted({c for d in out.values() for c in d["amounts"] if c not in known})
    if unknown:
        raise DataValidationError(f"{path.name}: categories missing from config/composition_classes.json: {unknown}")
    return out


def parse_currency(path: Path) -> dict:
    """Raw currency records -> {"as_of": date, "amounts": {currency: amount KZT}} (latest date only)."""
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list) or not records:
        raise DataValidationError(f"{path.name}: empty currency answer")
    dates = {r["repDate"] for r in records}
    if len(dates) != 1:
        raise DataValidationError(f"{path.name}: expected one reporting date, got {sorted(dates)}")
    amounts: dict = {}
    for r in records:
        amounts[r["t49_05col"]] = amounts.get(r["t49_05col"], 0.0) + float(r["t49_06col"])
    return {"as_of": dates.pop(), "amounts": amounts}


def load_composition() -> dict:
    """
    {key: {"by_date": {...}, "currency": {...}, "files": [...], "pull_date"} or {"missing": reason}}.
    A fund without saved files is reported as missing — never estimated.
    """
    out = {}
    for key in COMPOSITION_KEYS:
        p, c = RAW_DIR / portfolio_file(key), RAW_DIR / currency_file(key)
        if not (p.exists() and c.exists()):
            out[key] = {"missing": "not collected (no raw file in data/raw/)"}
            continue
        out[key] = {"by_date": parse_portfolio(p), "currency": parse_currency(c),
                    "files": [p.name, c.name], "pull_date": pull_date(p),
                    "source": "ENPF JSC, invest.enpf.kz (getPortfolioByIdNew, getLastPortfolioByCurrency)"}
    return out


# =====================================================================
# 4. Everything on one monthly calendar (offline, deterministic)
# =====================================================================

def build_monthly_dataset():
    """
    Returns (monthly DataFrame, list of info dicts, join report), read from data/raw/ only.

    Columns: one per manager (month-end unit value), 'cpi_mom_index', 'base_rate_pct'
    (risk-free rate). Index: months (PeriodIndex). The deposit series is not loaded since GA2
    (instructor feedback F1). The join report says which months have all series and which
    months are dropped when only the common window is used (for the honesty panel).
    """
    daily, infos = load_all()
    cpi, cpi_info = load_cpi()
    rf, rf_info = load_base_rate()

    frame = pd.DataFrame({k: month_end_levels(s) for k, s in daily.items()})
    frame[CPI_COL] = cpi
    frame[RF_COL] = rf
    frame = frame.sort_index()

    macro_ok = frame[[CPI_COL, RF_COL]].notna().all(axis=1)
    common = frame.index[macro_ok & frame[config.BENCHMARK].notna()]
    join = {
        "common_first_month": str(common[0]) if len(common) else None,
        "common_last_month": str(common[-1]) if len(common) else None,
        "common_months": len(common),
        "months_without_cpi": [str(p) for p in frame.index[frame[CPI_COL].isna()]],
        "months_without_rf": [str(p) for p in frame.index[frame[RF_COL].isna()]],
    }
    return frame, infos + [cpi_info, rf_info], join


# =====================================================================
# 5. REFRESH — the only code that uses the network (scripts/fetch_data.py)
# =====================================================================

def _get(url: str, params=None) -> requests.Response:
    # 300 s: the NBK Excel export of eleven years of daily rates is slow to build
    resp = requests.get(url, params=params, timeout=300, headers={"User-Agent": "Mozilla/5.0"})
    resp.raise_for_status()
    return resp


def _today() -> pd.Timestamp:
    """Today's date for the freshness check (a function so tests can fix it)."""
    return pd.Timestamp(date.today())


def _check_enpf_download(staged: Path, name: str) -> None:
    """A downloaded ENPF file: the same checks as on load, plus freshness and consistency with the
    file it replaces (same start, no shorter history, published values unchanged)."""
    new = check_unit_values(drop_placeholder(parse_raw_file(staged))[0], name)
    current = RAW_DIR / name
    old = drop_placeholder(parse_raw_file(current))[0] if current.exists() else None
    check_fresh_and_consistent(new, old, name, _today())


def _sources():
    """Every raw file: canonical name, how to download it, metadata, how to check it alone."""
    today = date.today()
    stat = "Bureau of National Statistics (stat.gov.kz), dynamic tables"
    out = []
    for key, m in MANAGERS.items():
        name = enpf_file(key)
        out.append({
            "name": name, "url": API_URL, "params": {"id": m["api_id"]},
            "meta": {"source": "ENPF JSC, invest.enpf.kz platform, public API", "api_id": m["api_id"],
                     "manager": m["label"], "series": "Pension asset unit value, KZT, daily"},
            "check": lambda p, name=name: _check_enpf_download(p, name),
        })
    out += [
        {"name": CPI_FILE, "url": config.STAT_FILE_URL.format(element_id=config.STAT_CPI_ELEMENT_ID),
         "params": None, "meta": {"source": stat, "series": "CPI and its components, % of previous month"},
         "check": parse_cpi_main},
        {"name": CPI_SECTIONS_FILE,
         "url": config.STAT_FILE_URL.format(element_id=config.STAT_CPI_SECTIONS_ELEMENT_ID),
         "params": None, "meta": {"source": stat, "series": "CPI by main sections, one sheet per year"},
         "check": parse_cpi_sections},
        {"name": BASE_RATE_FILE, "url": config.BASE_RATE_API_URL,
         "params": {"from": config.BASE_RATE_FROM, "to": today.isoformat()},
         "meta": {"source": "National Bank of Kazakhstan, open data API (data.nationalbank.kz)",
                  "series": "Base rate decisions: effective date, rate % per year, corridor"},
         "check": lambda p: parse_base_rate(p, pd.Period(today, "M") - 1)},
    ]
    # Portfolio composition (F7). The deposit file is no longer refreshed (F1).
    for key in COMPOSITION_KEYS:
        api_id = MANAGERS[key]["api_id"]
        meta = {"source": "ENPF JSC, invest.enpf.kz platform, public API", "api_id": api_id,
                "manager": MANAGERS[key]["label"]}
        out.append({"name": portfolio_file(key), "url": config.ENPF_PORTFOLIO_URL, "params": {"id": api_id},
                    "meta": {**meta, "series": "Pension asset portfolio by asset class, KZT, monthly"},
                    "check": parse_portfolio})
        out.append({"name": currency_file(key), "url": config.ENPF_CURRENCY_URL, "params": {"id": api_id},
                    "meta": {**meta, "series": "Pension asset portfolio by currency, KZT, latest date"},
                    "check": parse_currency})
    # Official USD/KZT, daily, from the free float of the tenge (Strategy tab: currency stress)
    out.append({"name": USD_KZT_FILE, "url": config.NBK_USD_KZT_EXCEL_URL,
                "params": {"rates[]": config.NBK_USD_RATE_ID, "beginDate": config.USD_KZT_FROM,
                           "endDate": today.strftime("%d.%m.%Y")},
                "meta": {"source": "National Bank of Kazakhstan, official exchange rates (nationalbank.kz archive, Excel export)",
                         "series": "USD/KZT official rate, every calendar day"},
                "check": parse_usd_kzt})
    return out


class RefreshRollbackError(RuntimeError):
    """Replacing the snapshot failed AND restoring the previous files failed too (manual action needed)."""


def _replace(src: Path, dst: Path, attempts: int = 5) -> None:
    """os.replace with a few short retries: on Windows a virus scanner or another reader can hold
    a file for a moment, which makes the first attempt fail with PermissionError."""
    for i in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i == attempts - 1:
                raise
            time.sleep(0.2 * (i + 1))


def _commit(pairs: list[tuple[Path, Path]]) -> None:
    """
    Move every staged file onto its canonical path as one unit.
    1. Back up every canonical file that will be replaced (copies: nothing changes yet).
    2. Replace the files one by one, remembering which are done.
    3. If any replace fails: put back the backups of the files already replaced, delete the new
       files that had no previous version, and re-raise — data/raw/ is as before.
       If even that fails, RefreshRollbackError names the backup folder to restore by hand.
    The backup folder is deleted when everything succeeded (or was rolled back).
    """
    backup = RAW_DIR / f"_backup_{datetime.now():%Y%m%d%H%M%S}"
    backup.mkdir()
    had_old = {}
    try:
        for _, final in pairs:
            had_old[final] = final.exists()
            if had_old[final]:
                shutil.copy2(final, backup / final.name)
    except Exception:
        shutil.rmtree(backup, ignore_errors=True)
        raise

    done = []
    try:
        for staged, final in pairs:
            _replace(staged, final)
            done.append(final)
    except Exception as err:
        try:
            for final in reversed(done):
                if had_old[final]:
                    _replace(backup / final.name, final)
                else:
                    final.unlink()
        except Exception as rb_err:
            raise RefreshRollbackError(
                f"Replacing data/raw/ failed ({err}) and the rollback failed too ({rb_err}). "
                f"The previous files are in {backup}: copy them back into data/raw/ by hand.") from err
        shutil.rmtree(backup, ignore_errors=True)
        raise
    shutil.rmtree(backup, ignore_errors=True)


def refresh_raw_data(only: set[str] | None = None) -> list[dict]:
    """
    Download every source (or only the files named in `only`), validate everything, then replace the
    canonical files in data/raw/. All-or-nothing:
      * a failed download or check -> the staged files are deleted, data/raw/ untouched;
      * a failed replace (e.g. a file locked on Windows) -> the files already replaced are
        restored from a backup, so data/raw/ is again exactly as before (see _commit).
    Data files and their .meta.json are staged and committed together.
    Returns the metadata written for each file.
    """
    sources = _sources()
    if only:
        unknown = set(only) - {s["name"] for s in sources}
        if unknown:
            raise ValueError(f"unknown raw files {sorted(unknown)}")
        sources = [s for s in sources if s["name"] in only]
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    staged = []          # (staged data path, final data path, metadata)
    pairs = []           # every (staged path, final path), data files and .meta.json files
    try:
        for src in sources:
            resp = _get(src["url"], src["params"])
            final = RAW_DIR / src["name"]
            if final.suffix == ".xlsx" and not resp.content.startswith(b"PK"):   # an .xlsx is a zip archive
                raise DataValidationError(f"{src['url']} did not return an Excel file "
                                          f"(Content-Type {resp.headers.get('Content-Type')})")
            tmp = RAW_DIR / f"_staged_{src['name']}"        # keeps the extension: openpyxl needs .xlsx
            tmp.write_bytes(resp.content)                   # exactly as received
            meta = {**src["meta"], "file": src["name"], "url": resp.url,
                    "pulled_at": datetime.now().isoformat(timespec="seconds"), "bytes": len(resp.content)}
            staged.append((tmp, final, meta))
            pairs.append((tmp, final))
            src["check"](tmp)
        # checks that need two files together
        tmp_of = {final.name: tmp for tmp, final, _ in staged}
        if CPI_FILE in tmp_of or CPI_SECTIONS_FILE in tmp_of:
            combine_cpi(parse_cpi_main(tmp_of.get(CPI_FILE, RAW_DIR / CPI_FILE)),
                        parse_cpi_sections(tmp_of.get(CPI_SECTIONS_FILE, RAW_DIR / CPI_SECTIONS_FILE)))
        for tmp, final, meta in staged:
            tmp_meta = RAW_DIR / f"_staged_{meta_path(final).name}"
            tmp_meta.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
            pairs.append((tmp_meta, meta_path(final)))
        _commit(pairs)
    except Exception:
        for tmp, _ in pairs:
            tmp.unlink(missing_ok=True)
        raise
    return [m for _, _, m in staged]
