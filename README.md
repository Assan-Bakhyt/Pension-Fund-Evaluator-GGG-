# Pension Fund Evaluator

A web app for a Kazakhstani saver deciding whether to move pension savings from ENPF (managed by the National Bank) to a private investment portfolio manager (IPM). It compares the five private managers with **ENPF / NBK** on the same window: returns, risk in tenge, **M² vs ENPF** with an honest interval, what each portfolio invests in, a scenario to retirement, and the GA2 **Rule Lab** with its evidence pack.

## Run (one command, offline, no Node.js)

Requires Python 3.10+ (tested with 3.12). From the project folder:

**macOS / Linux**
```
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && python app.py
```

**Windows (PowerShell)**
```
python -m venv .venv; .venv\Scripts\Activate.ps1; pip install -r requirements.txt; python app.py
```

The browser opens http://127.0.0.1:8000. The compiled frontend is committed in `frontend/dist/`, so no Node.js is needed to run it (`python app.py --no-browser --port 8080` for other options).

Screens: **Strategy** (main: the team's rule B1 — recommended split between ENPF/NBK and private managers with minimum volatility and non-negative expected real return, plus how the rule did on past months, including the test period 2025-04 – 2026-08, opened once on 2026-12-11) · **Compare** (return-comparison chart, KPIs, main answer, risk summary, part transfer, all managers on one picture, "For specialists" table, honesty panel) · **Risk** (in plain words, in ₸) · **Portfolios** (asset structure from ENPF disclosures) · **Rule Lab** (GA2: Rule Card, verdict, E1–E8 tables, trial ledger; opened from the footer link) · **About data** (honesty panel, files, formulas). Light and dark theme (button top right). Interface in English, Russian and Kazakh (EN / RU / KZ switch top right; texts in `frontend/src/i18n.tsx`, the choice is remembered in the browser). Numbers do not change with the language; text written by the team in RULE_CARD.md / RESULT_CARD.md and the official ENPF category names are shown as written.

## Data snapshot (deterministic, offline)

The app **never downloads anything**. It reads the fixed snapshot of official files in `data/raw/`, so every run shows the same numbers and the Rule Lab matches `evidence/`. To update the snapshot (needs internet):
```
python scripts/fetch_data.py            # download, validate, overwrite data/raw/ (all-or-nothing)
python scripts/fetch_data.py --check    # no network: summarise the current snapshot
python scripts/make_evidence.py         # then regenerate evidence/ and commit both together
```

## Tests (one command)

```
pytest -v
```
GA1 known-answer tests (`test_core.py`, synthetic data, Excel recomputation in `annex/`), GA2 canary (`test_canary.py`), costs and drawdown (`test_costs_drawdown.py`), risk/forecast/base-rate known answers (`test_risk_forecast.py`), data snapshot and refresh (`test_data_snapshot.py`), API incl. "no deposit comparison" and "Rule Lab = evidence file" (`test_api.py`). Hand-computed toy test (`test_toy_backtest.py`, steps in `docs/TOY_EXAMPLE.md`); why the canary tests catch look-ahead: `docs/CANARY.md`.

## Rebuilding the frontend (developers only)

```
cd frontend && npm install && npm run build      # writes frontend/dist/ (commit it)
npm run dev                                       # live reload; proxies /api to python app.py on :8000
```

## Project structure

| File / folder | Layer | What it does |
|---|---|---|
| `src/pfe/config.py` | Settings | Paths, managers, windows, bootstrap, forecast and Rule Lab settings |
| `src/pfe/data/enpf.py` | Data | Reads the snapshot (no network); `refresh_raw_data()` (only via `scripts/fetch_data.py`) downloads ENPF unit values and portfolio structure, CPI (stat.gov.kz) and the NBK base rate |
| `src/pfe/data/validate.py`, `cards.py`, `trials.py`, `rulelab.py` | Data | Checks; RULE/RESULT cards; trial ledger; Rule Lab inputs |
| `src/pfe/core/metrics.py` | Core | GA1 formulas + risk in plain words |
| `src/pfe/core/views.py` | Core | Every number of the Overview, Risk, Portfolios and Forecast screens |
| `src/pfe/core/backtest.py`, `inference.py`, `evidence.py`, `rule.py` | Core | GA2 engine, intervals, E1–E8; the rule (team) |
| `src/pfe/core/forecast.py` | Core | Monte Carlo scenario from today |
| `app.py` | API | FastAPI: JSON from the core + the compiled frontend |
| `frontend/` | Screen | React + TypeScript + Tailwind (design: `docs/brief/DESIGN.md`); renders JSON only |
| `config/composition_classes.json` | Settings | ENPF asset categories → display classes |
| `data/raw/` · `evidence/` · `trials.csv` | Data / Evidence | Raw official files · generated evidence · append-only trial ledger |
| `annex/` · `docs/` | Checks / Docs | Hand-verification workbook · METHODS.md, briefs |

## Updating the register of managers (no code changes)

When ENPF changes the register (a new manager, a closure, new age limits):
1. Save the new screenshot or PDF to `data/raw/registry/` (legal documents to `data/raw/legal/`) with the pull date in the name.
2. Edit `config/ipm_registry.yaml` (managers, colours, `transfer_status`, `age_limits`) and `config/pension_rules.yaml` (legal facts with `source` and `as_of`).
3. Set `verified: true` only after checking the source, then run `pytest` (the register is validated: unique ids and colours, sources present).

## API keys

None: ENPF, stat.gov.kz and nationalbank.kz data are public.

Historical data and model scenarios — not a forecast guarantee, not investment advice.

## Final: Fresh Series Drill, forward ledger, sensitivity

```
python scripts/run_drill.py path/to/new.csv --with-tests   # frozen rule B1 on an unseen CSV + canary/known-answer tests (~5 s)
python scripts/run_drill.py new.csv --benchmark cash --rf-annual 4 --inflation-annual 3   # documented settings only
python scripts/forward_ledger.py            # dry run: today's B1 signal and position; --append writes forward_ledger.csv
python scripts/bootstrap_sensitivity.py     # annex/bootstrap_sensitivity.csv: M² intervals for blocks 1/3/6/12
python scripts/dossier_numbers.py [--write]  # DOSSIER.md and RESULT_CARD.md: check / refill every number from evidence/
python scripts/export_dossier.py             # docs/dossier/DOSSIER.pdf (Chrome/Edge headless; refuses stale numbers)
```
The drill writes `evidence/drill/<file>/` (settings, data problems with line numbers, evidence table E1–E8, chart on the same window, result-card template whose verdict words the team fills) and appends its configurations to `trials_drill.csv` (`--no-trials` for rehearsals). Input contract: DATA.md §10; method: docs/METHODS.md §D; decisions #49–#54.

Pages not in the menu but served by the app: Forecast (`#/forecast`, scenario) and the Rule Lab (`#/rulelab`, GA2 evidence; also linked in the footer).

## Interface (DECISIONS #65)

Menu: **My strategy** (`#/strategy`: a short quiz, then the result) · **Choose yourself** (`#/strategy/compare`) · Compare · Risk · Funds. The start page is `#/home`. Footer: About data, Rule B1 (`#/strategy/b1`), Rule Lab. Design reference: `docs/DESIGN_SPEC.md` and `docs/*.dc.html`.

## Personalized Strategy (`#/strategy`, "My strategy")

The Strategy page has three sub-sections (DECISIONS #60): **My strategy** (default), **Compare yourself** (the
calculator with five objectives, `#/strategy/compare`) and **Rule B1** (research rule and backtest, `#/strategy/b1`).
My strategy: about you → preferences (three risk questions, loss limit, NBK share auto/manual) → portfolio with a
decision (TRANSFER / TRANSFER_CAUTION / KEEP_ENPF / INFEASIBLE), the comparison with 100% NBK and, under "More
details", stresses, filters PASS/FAIL and recovery. Core `src/pfe/core/profile.py`, API `POST /api/advisor` with
`objective: "personal"`, parameters `config/advisor_demo.json` → `personal`, method docs/METHODS.md §P, decisions
#58–#59, sensitivity `python scripts/personal_sensitivity.py` → `annex/personal_sensitivity.csv`.

## Pension Advisor Kazakhstan 2.0 ("Compare yourself")

After installing the requirements (`python -m pip install -r requirements.txt`) run `python app.py` and open
`http://127.0.0.1:8000`. The calculator is the "Compare yourself" sub-section of the Strategy page
(`#/strategy/compare`); the research rule B1 is the "Rule B1" sub-section (`#/strategy/b1`).

The expert stress shocks (rule card table R7) and the slider defaults are in `config/advisor_demo.json`. Returns,
risk and USD shares come from the saved ENPF data; the currency shock from official NBK rates
(`data/raw/nbk_usd_kzt.xlsx`). The 24-month projection is a scenario, not a forecast. An Excel file with 125
scenarios and the demo assumptions is linked under "Method and Excel". Model assumptions: `ASSUMPTIONS.md`;
limitations: `LIMITATIONS.md`.
