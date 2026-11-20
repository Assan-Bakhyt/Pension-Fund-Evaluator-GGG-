# REUSE_CHANGES.md

Template: GA2 brief §8.4. Feedback items F1–F7: instructor remarks at the GA1 defence (docs/brief/04_GA2_MUST_HAVE_PROFESSOR_FEEDBACK.md).

**Reused from Assignment 1:**
- data loader `data.py` → `src/pfe/data/enpf.py` (ENPF unit values, CPI parser, placeholder cleaning, monthly calendar; logic unchanged);
- every GA1 formula `core.py` → `src/pfe/core/metrics.py` (unchanged; new functions appended);
- the GA1 known-answer tests (rebuilt on 2026-11-18 after the local cache was lost: `tests/test_core.py`, annex workbook — DECISIONS #16);
- the GA1 page content, now on the Compare screen: manager vs ENPF story, the "For specialists" table (Sharpe ± SE, Sortino, beta/R², correlation, tracking error, information ratio, hit rate, autocorrelation), the part-transfer block (one-off vs monthly rebalancing, diversification benefit), the CPI "keep up with prices" line and the honesty panel (incl. months dropped in the join); `annex/` sheet 5 recomputes the screen's headline numbers from `data/raw/` (GA1 check 3).

**New:**
- backtest engine `src/pfe/core/backtest.py` (lagged position, out-position return, costs, turnover), inference `src/pfe/core/inference.py` (paired circular block bootstrap, Holm, best-of-N noise Sharpe, break-even cost), evidence pack `src/pfe/core/evidence.py` (E1–E8, one function for the screen and for `evidence/`), Rule Lab inputs `src/pfe/data/rulelab.py`, `src/pfe/data/cards.py`;
- the rule stub `src/pfe/core/rule.py` — the rule itself (RULE_CARD.md R3–R5) is written by the team;
- screens' numbers `src/pfe/core/views.py`, forecast `src/pfe/core/forecast.py`;
- product: FastAPI `app.py` (`python app.py`) serving a React + TypeScript + Tailwind frontend compiled to `frontend/dist/` (no Node.js needed to run);
- `trials.csv`, `evidence/`, `scripts/make_evidence.py`, GA2 tests (canary, costs and drawdown, risk/forecast, API).

**Changed after feedback** (instructor, GA1 defence; implemented 2026-11-18):
- **F1 — "do not compare with deposits".** Every deposit series, card, line and ticker removed from all screens; the comparison set is ENPF/NBK (benchmark) vs the five private managers (and, once defined, the Rule Lab strategy). The risk-free rate inside Sharpe/M² and the cash return in the backtest is now the **NBK base rate**, not a deposit rate (DECISIONS #19). Files: `src/pfe/data/enpf.py`, `src/pfe/core/views.py`, `frontend/src/pages/*`. Test: `tests/test_api.py::test_no_deposit_comparison_in_any_screen`.
- **F2 — the return-comparison chart first.** Overview opens with the chart of all five managers vs ENPF/NBK on the same window, selected manager highlighted, tabs "Cumulative growth" / "Annual returns", window and "as of" printed (default until the team confirms the exact chart — DECISIONS #27).
- **F3 — easy and understandable.** Three-step guided controls with defaults, one main answer sentence generated from core outputs, tooltips with formulas, "For specialists" collapsed, amounts in tenge.
- **F4 — explain risk.** New Risk screen: worst fall in ₸ with dates, recovery months, typical yearly swing, bad month (5% VaR) in ₸, real return, risk-level scale, M² explained at equal risk, rolling 12-month return and volatility; M² intervals with a Holm adjustment for comparing five managers (DECISIONS #20, #21).
- **F5 — a forecast.** New Forecast screen: Monte Carlo from today to retirement, 10 000 paths, fixed seed, joint block bootstrap of manager/ENPF/CPI history, contributions, P5–P95 fan chart, nominal and real, labelled SCENARIO, assumptions listed (DECISIONS #25). Not part of the GA2 evidence.
- **F6 — look from now forward.** Trailing windows 1Y/3Y/5Y/Max all ending at the latest month (default 5Y); "as of" on every screen; the user's savings today are the starting point; Rule Lab "Today" card (filled once the rule is frozen) (DECISIONS #28).
- **F7 — what the portfolios invest in.** New Portfolios screen from official ENPF disclosures (invest.enpf.kz): asset classes and currency for ENPF/NBK and each manager, as of date, source, category mapping in `config/composition_classes.json` (DECISIONS #22).
- Also: interface in English / Russian / Kazakh; technical detail (files, formulas, trial ledger, Rule Card) folded into collapsed sections so a non-specialist sees plain answers first (F3).
- Also: Streamlit screen replaced by the React frontend served by FastAPI (DECISIONS #26).

**Dropped:**
- **The KZT bank-deposit comparison and benchmark** (lines, "what 1 mln ₸ became on a deposit", deposit verdict) — instructor feedback F1 at the GA1 defence: the product must focus on the pension managers vs ENPF/NBK. The raw file `data/raw/nbk_deposit_rates.xlsx` stays (raw files are never deleted) but is no longer loaded or refreshed (DECISIONS #19).
- The Streamlit screen (`pages/`, `src/pfe/ui/style.py`) — replaced, not deleted from history (git).

**Changed after feedback / new vision v3** (team product vision, docs/context/05; phase B implemented 2026-11-20):
- **§2 Register.** Managers, colours, legal status and age limits now come from `config/ipm_registry.yaml`, legal facts from `config/pension_rules.yaml` (source, as-of, verified flag) instead of code. Reason: ENPF changes the register (Tansar Capital added, Halyk Global Markets closed); updating it must not need code. Tests: `tests/test_registry.py`.
- **§3 Age first.** Age (18–100) and sex give each manager's eligibility from the core (`pfe/core/eligibility.py`); unavailable managers stay visible, greyed, with the reason; one summary line. Reason: whether a transfer is possible depends on who the saver is. Tests: `tests/test_eligibility.py` (incl. the 80-year-old scenario).
- **§4 Multi-select.** Checkboxes for every company incl. ENPF/NBK, one fixed colour per company everywhere, end-of-line labels, one common window printed with the company that limits it and a "Drop" button, status and portfolio-type columns, "Only available to me" filter. Reason: compare several managers honestly on the same months.
- **§2.2 Threshold removed.** No minimum-sufficiency caption or check anywhere. Reason: transfers up to 100% of OPV since 7 Sep 2026.
- **Halyk Global Markets warning.** Red badge and a persistent red banner on every page while it is ticked; it cannot receive savings in the part-transfer block.
- **§5 Pension mix** (phase C, 2026-11-20). New page: a share for each ticked available manager, ENPF/NBK keeps the rest; buy-and-hold; ₸ result, CAGR, volatility, drawdown, Sharpe ± SE, M² vs ENPF/NBK with interval, diversification effect, correlations, contribution of each part, plain-language answer; labelled HYPOTHETICAL. The mix also appears on the Compare chart, table and map. Reason: the law allows several managers, and savers asked "what if 40% BCC, 30% Alatau, the rest in ENPF?". The GA1 part-transfer block (one manager, monthly rebalancing) stays on the Compare page. Tests: `tests/test_mix.py`.
- Not done yet: phase D (annual rebalancing on screen, mix in the forecast, Rule Lab applicability, "Legal status & registry" section).
