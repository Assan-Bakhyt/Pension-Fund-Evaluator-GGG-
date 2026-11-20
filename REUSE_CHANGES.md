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
