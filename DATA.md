# DATA.md — every series, its source and how we checked it

All series are monthly and in **KZT**. Every raw file in `data/raw/` is kept exactly as downloaded, next to a `.meta.json` with the source URL and pull time. **No raw file is edited by hand** (since 2026-11-18; see §2 and DECISIONS #16). The app and the tests **never download**: they read this fixed snapshot, so the numbers are the same on every run and match `evidence/`. The snapshot is updated only by `python scripts/fetch_data.py`, which downloads every source into temporary files, validates all of them, and only then overwrites the canonical files (one file per series, no date in the name; the pull time is in `.meta.json`, earlier versions are in git history). If any download or check fails, `data/raw/` is not changed.

**Current pull: 2026-11-18** (the original GA1 pull of 2026-10-17/18 was lost together with the local cache; the series were downloaded again from the same official sources).

## 1. Pension asset unit values (UV) — ENPF and private managers

| Item | Value |
|---|---|
| Source | ENPF JSC, public API of invest.enpf.kz (no key): `https://invest.enpf.kz/api/invest/getUEById?id=<id>`. The GA1 endpoint `getUEByName?name=<name>` returns 404 since 2026-11. |
| What it is | Daily value of one pension "unit" (like a fund share price), KZT |
| Adjusted? | Net of the manager's fees; no dividends to add — the unit value already includes all income |
| Frequency used | Monthly: value on the 1st day of month M+1 = end of month M (ENPF reporting convention) |
| Raw files | `enpf_ue_<CODE>.json` + `.meta.json` (URL with the id, `api_id`, pull time) |

| Manager | Code | API `id` | Raw rows | First real value | Last value (UV of end of month) | Placeholder rows dropped | Used in the app |
|---|---|---|---|---|---|---|---|
| ENPF (National Bank) | NBRK | 1 | 10 478 | 15.01.1998 | 01.10.2026 (Sep-2026) | 0 | benchmark |
| Alatau City Invest | ALATAU | 5 | 2 053 | 12.03.2021 | 01.10.2026 | 23 | yes |
| BCC Invest | BCC | 8 | 2 051 | 12.03.2021 | 01.10.2026 | 21 | yes |
| Halyk Global Markets | HGM | 9 | 2 053 | 12.03.2021 | 01.10.2026 | 23 | yes |
| Halyk Finance | HF | 11 | 1 400 | 15.12.2022 | 01.10.2026 | 13 | yes |
| Centras Securities | CENTRAS | 12 | 2 037 | 30.03.2021 | 01.10.2026 | 25 | yes |
| Tansar Capital | TANSAR | 25 | 198 | 07.04.2026 | 01.10.2026 | 20 | no — 5 monthly returns, too short (DECISIONS #7) |

**How the ids were matched.** The API answer contains only `dataDate` and `dataValue`, no portfolio name. `scripts/probe_enpf_ids.py` scans ids 1–20: ids 1, 5, 8, 9, 11, 12 return data, the rest are empty. Each series was identified by the date of its first real value and its 12-month return 01.12.2024 → 01.12.2025, which equals the official figure in §5 for all six (to 0.01%). Tansar is not in 1–20; id 25 was found by scanning 21–40 and identified by its start date 07.04.2026. Mapping stored in `src/pfe/config.py` (`ENPF_IDS`).

**Data problems found**
- Before the first transfer of money the API returns a placeholder value of **100**; on the start date the UV is set equal to ENPF's UV (≈899 KZT in March 2021). Without cleaning this looks like a +800% one-day return. `drop_placeholder()` in `src/pfe/data/enpf.py` removes everything before that jump; the number of rows dropped is shown in the honesty panel.
- Moves of ±4–6% in February–April 2022 are real (tenge devaluation), not errors.
- Publication lag: the last value is the 1st of the previous month (≈1.5 months behind today).
- Survivorship: only managers active today are available; managers that left the market (e.g. Jusan Invest) are not in the API.

## 2. Consumer price index (CPI)

| Item | Value |
|---|---|
| Source | Bureau of National Statistics (stat.gov.kz) → Prices → Dynamic tables, file API `https://stat.gov.kz/api/iblock/element/<id>/file/ru/` |
| Main file | `stat_cpi.xlsx` — element **14511** "Индекс потребительских цен и его составляющие за 2022-2026гг.", column "К предыдущему месяцу → товары и услуги". January 2022 – October 2026 |
| Early months | `stat_cpisect.xlsx` — element **1550** "Индекс потребительских цен по 13 основным разделам", one sheet per year since 2008, block "к предыдущему месяцу" → row "Товары и услуги". Used **only for January–December 2021**, the months before the main file starts |
| Unit | Index, previous month = 100 (100.7 = +0.7% in the month) |
| Period used | January 2021 – October 2026 (70 months) |
| Adjusted? | Not applicable (official index, not seasonally adjusted) |
| Checks in code | `src/pfe/data/validate.py`: monthly, no missing months, every value in [90, 115] |

**Data problems found**
- The main table starts in 2022. In GA1 the 2021 rows were typed by hand into the raw file from two BNS press releases. That is no longer needed: the same official site publishes 2021 in table 1550, so 2021 is now read from an unchanged official file. The values are identical to the GA1 ones: 100.6, 100.7, 100.6, 100.9, 100.7, 101.1, 100.7, 100.5, 100.4, 100.7, 100.7, 100.6 (they compound to 8.51% against the official 8.4% for 2021 — rounding of monthly values to 0.1).
- Table 1550 mixes units: sheets up to 2025 give the **change** in % (0.6 = +0.6%), the 2026 sheet gives the **index** (100.6). The parser reads values below 50 as a change and converts them to an index (100 + value), and rounds to 4 decimals to remove float noise stored in the file (e.g. 1.0999999999999943).
- Cross-check of the two official files: on the **58 months both cover (Jan-2022 – Oct-2026) the largest difference is 0.00**. The loader stops with an error if the two ever differ by more than 0.05.

## 3. Risk-free rate — NBK base rate (since GA2)

| Item | Value |
|---|---|
| Source | National Bank of Kazakhstan, open-data API `https://data.nationalbank.kz/api/v1/data/base-rate?from=2020-01-01&to=<today>` (no key) |
| File | `nbk_base_rate.json` — every decision: effective date, rate % per year, corridor |
| Unit | % per year |
| Period | decisions from 04.02.2020; monthly values March 2020 – October 2026 (80 months) |
| How used | risk-free rate inside Sharpe and M², and the return of the cash ("out") position in the backtest. Monthly value = average of the rate in effect on each calendar day of the month (a step function between decisions); monthly rate = (1 + y)^(1/12) − 1 |
| Checks in code | `validate.py`: monthly, no missing months, every value in [0, 40]; known answer in `tests/test_risk_forecast.py` |

Sample of the raw decisions (2022): 24.02 13.50% · 26.04 14.00% · 26.07 14.50% · 27.10 16.00% · 06.12 16.75%. [team: cross-check two dates against NBK press releases.]

## 3a. Official USD/KZT rate (Strategy tab, currency stress)

| Item | Value |
|---|---|
| Source | National Bank of Kazakhstan, official market exchange rates, Excel export `https://nationalbank.kz/ru/exchangerates/ezhednevnye-oficialnye-rynochnye-kursy-valyut/excel?rates[]=5&beginDate=01.09.2015&endDate=<today>` (`rates[]=5` = USD) |
| File | `nbk_usd_kzt.xlsx` + `.meta.json` (pulled 2026-12-03; `python scripts/fetch_data.py --only nbk_usd_kzt.xlsx`) |
| Unit | ₸ per 1 USD, one value per calendar day |
| Period | 01.09.2015 – pull date; monthly level = rate on the 1st of month M+1 (= end of M), first level 2015-08 = 237.66 |
| How used | monthly change s_t = K_t/K_{t−1} − 1; 5th percentile over the rule card's reference period only, 2021-04 – 2026-08 (65 changes, R7) = −3.75%, worst month 2022-05 (−7.10%) — the 1-month currency stress of the Strategy tab (DECISIONS #46; the earlier −3.93% over 2015-09 – 2026-11 is no longer used). The file keeps the rates from 2015 for reference |
| Checks in code | `enpf.parse_usd_kzt`: header Date/USD_quant/USD, every calendar day present, values in [50, 5000], monthly series without gaps; snapshot test in `tests/test_advisor.py` |

Why the Excel export and not the NBK RSS feed: the RSS archive has no rates for 28.07–28.08.2023, so a month-end value would be missing; the Excel export is complete and comes in one request (DECISIONS #44).

## 3b. Tenge deposit rate — NOT USED SINCE GA2

Instructor feedback F1 (GA1 defence): no comparison with deposits, and the deposit rate is not the risk-free rate either (DECISIONS #19). `nbk_deposit_rates.xlsx` stays in `data/raw/` (raw files are never deleted) but is no longer loaded into any view or refreshed. Its GA1 description and checks remain in git history.

## 4. Analysis window

Default: **trailing windows ending at the latest month with every series** — Last 1Y / 3Y / **5Y (default)** / Max, all ending September 2026 (F6). Max = April 2021 – September 2026, 66 monthly returns (base = end of March 2021). Halyk Finance has January 2023 – September 2026 (45 months) and is compared with ENPF on its own months; its line starts later on the chart.

## 5. Official cross-checks (at least two dates per series)

"Our value" recomputed from the 2026-11-18 raw files. "Official" figures as recorded and checked by the team in GA1.

| Series | Check | Our value | Official | Result |
|---|---|---|---|---|
| ENPF (NBK) UV | 12-month return 01.12.2024 → 01.12.2025 | 9.69% | 9.69% (ENPF report) | MATCH |
| BCC Invest UV | 12-month return 01.12.2024 → 01.12.2025 | 10.13% | 10.13% | MATCH |
| BCC Invest UV | 12-month return 01.09.2025 → 01.09.2026 | 10.95% | 10.95% (invest.enpf.kz) | MATCH |
| Alatau City Invest UV | 12-month return 01.12.2024 → 01.12.2025 | 11.11% | 11.11% | MATCH |
| Centras Securities UV | 12-month return 01.12.2024 → 01.12.2025 | 15.72% | 15.72% | MATCH |
| Halyk Global Markets UV | 12-month return 01.12.2024 → 01.12.2025 | 10.50% | 10.50% | MATCH |
| Halyk Finance UV | 12-month return 01.12.2024 → 01.12.2025 | 9.45% | 9.45% | MATCH |
| CPI | Jan–Dec 2022 compounded | 20.35% | 20.3% (BNS) | MATCH (rounding) |
| CPI | Sep 2025 – Aug 2026 compounded | 9.92% | 9.8% (BNS year-on-year) | MATCH (rounding) |

## 6. Synthetic data (tests only)

`tests/synthetic_data.py` holds `SYNTHETIC_TEST_DATA`: short made-up return series used only by `tests/test_core.py` and by the annex workbook `annex/ga1_hand_verification.xlsx` (built by `python scripts/make_annex.py`). They are labelled synthetic everywhere and never shown in the product.

## 7. Forecast inputs (F5)

| Item | Value | Source / status |
|---|---|---|
| Mandatory pension contribution (OPV) | 10% of monthly income, editable on screen | Social Code of the Republic of Kazakhstan (secondary sources cite art. 249); income cap of 50 minimum wages applied on the Strategy tab (fact `opv_income_cap` in `config/pension_rules.yaml`: OPV ≤ 10% × 50 × MZP = 425 000 ₸ a month in 2026), not on the Forecast screen. **[team: confirm the article on adilet.zan.kz]** |
| Employer contribution (OPVR, 1.5% in 2024 rising to 5% by 2028) | not modelled | enpf.kz materials; stated as a limit on the Forecast screen |
| Transfer to a private manager | the chosen share of **today's balance**; new contributions stay with ENPF/NBK | press reports (Sept 2026: up to 100%, earlier 50%, minimum-sufficiency thresholds). **[team: confirm with enpf.kz / adilet.zan.kz]** |
| History used for scenarios | the manager's and ENPF's monthly returns and CPI on their common months (BCC: Apr 2021 – Sep 2026) | §1, §2 |

## 8. Portfolio composition (F7)

| Item | Value |
|---|---|
| Source | ENPF JSC, invest.enpf.kz public API: `getPortfolioByIdNew?id=<id>` (asset class, monthly since Feb 2026) and `getLastPortfolioByCurrency?id=<id>` (currency, latest date) |
| Funds | ENPF/NBK (id 1), Alatau (5), BCC (8), HGM (9), Halyk Finance (11), Centras (12) |
| Files | `enpf_portfolio_<CODE>.json`, `enpf_currency_<CODE>.json` + `.meta.json` |
| As of | 01.10.2026 for all six (both cuts) |
| Unit | KZT; shares computed in `src/pfe/core/views.py` |
| Check | sum over asset classes = sum over currencies for every fund: difference 0.00% (also tested: `tests/test_api.py`) |

Category mapping (raw ENPF label → display class; `config/composition_classes.json`, an unknown label stops loading):

| Class | ENPF categories |
|---|---|
| KZ government securities & NBK notes | ГЦБ РК · Ноты НБРК · Депозиты НБРК · ЦБ местных исполнительных органов РК |
| KZ corporate, bank & quasi-state bonds | Облигации квазигосударственных организаций РК · Облигации БВУ · Корпоративные облигации эмитентов РК |
| Foreign government, corporate & IFI bonds | ГЦБ иностранных государств · Корпоративные облигации иностранных эмитентов · Облигации МФО |
| Equities, depositary receipts & fund units | Акции и ДР эмитентов РК · Акции и ДР иностранных эмитентов · Паи ИФ |
| Reverse repo & cash | Операции обратное РЕПО · Деньги на инвестиционных счетах |
| External management (NBK only) | Активы во внешнем управлении · Активы развитых стран · Активы развивающихся стран |
| Other | PPN · Прочие активы (дебиторская задолженность) · Обязательства к оплате по совершенным сделкам |

Note: "Депозиты НБРК" are placements with the central bank inside the pension portfolio, not a bank-deposit comparison.
Data problem: a manager can run more than one portfolio (e.g. "(Умеренный)", "(Консервативный)"); the portfolio shown is the one behind the same id as the unit values. Survivorship / news: ENPF announced the termination of its contract with Halyk Global Markets (kapital.kz, 2026) — **[team: check the date and how HGM's series and transfers are treated]**.

## 9. Register of managers and legal facts (product v3)

| File | Source | As of | Verified |
|---|---|---|---|
| `config/ipm_registry.yaml` | enpf.kz → Services → Register of investment portfolio managers; screenshot to be saved as `data/raw/registry/enpf_ipm_register_2026-11-20.png` (**not in the repo yet**) | 2026-11-20 | no — the team checks every entry |
| `config/pension_rules.yaml` | ENPF press release (100% transfer), ENPF instruction (several IPMs), red notes in the register; PDFs to be saved in `data/raw/legal/` (**not in the repo yet**) | 2026-11-20 | no |

- Tansar Capital's age limits (men < 60, women < 58) are a team statement of 2026-11-20: the red note is cut off in the screenshot.
- The percentage column of the register (`fee_by_period`) is **not displayed**: its meaning (share of investment income or of assets) is not confirmed.
- Return series per company and their coverage are shown on each company card (from `/api/meta`). Tansar Capital: May 2026 – Sep 2026, 5 monthly returns.
- The app states that unit values are net of manager fees; **the team must confirm this against the ENPF methodology** (open question v3 §2.3).

## 10. Fresh Series Drill input (Final F5, dossier D4; DECISIONS #49)

- **Accepted:** CSV with one date column and one or more price / unit-value columns (levels, not returns). Separator `,` `;` or tab; decimal `.` or `,`; thousands marks removed; UTF-8 or Windows-1251; lines starting with `#` are comments. Dates ISO (`2024-01-31`, `2024-01`, `20240131`), `dd.mm.yyyy`, `dd/mm/yyyy` or `mm/dd/yyyy` (ambiguous slashes read day-first and logged; `--date-format` overrides). Price column: `Adj Close`, else `Close`, else every numeric column (`--price-col` to choose).
- **Frequency:** daily, weekly or monthly → month-end level = last observation of the calendar month. Quarterly and annual series are refused (the frozen rule is monthly; nothing is interpolated).
- **Problems are logged, never fixed silently** (`problems.csv`, with line and column): duplicate dates (identical → warning; different values → error, later line kept), non-positive or non-numeric prices (error, value left out), unparseable dates (error, row left out), missing values and gaps (warning), unsorted rows (info, sorted), monthly moves above 50% (warning). `--strict` stops at the first error.
- **Other inputs:** inflation = official KZ CPI from the snapshot (§2), `--cpi-csv` (index levels) or `--inflation-annual` (an assumption, printed and saved); risk-free = NBK base rate from the snapshot (§3) or `--rf-annual`; benchmark = column NBRK/ENPF/NBK, ENPF/NBK from the snapshot (§1), or cash at the risk-free rate. If a required input is missing the status is **DATA_MISSING** naming the series — the run never substitutes a guess.
- **Fixtures** (SYNTHETIC, `tests/fixtures/`, made by `make_drill_fixtures.py`): `drill_single.csv` (monthly, ISO), `drill_panel_semicolon.csv` (`;`, decimal comma, dd.mm.yyyy, three series), `drill_broken.csv` (weekly, unsorted, duplicate, negative price, bad date, missing value).
