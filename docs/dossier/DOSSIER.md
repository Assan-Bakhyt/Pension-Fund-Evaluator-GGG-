<!--
DOSSIER skeleton (Final brief §3: max 8 pages + appendices). Export to DOSSIER.pdf for submission.
* Numbers live ONLY inside "generated" blocks, refilled from evidence/ by `python scripts/dossier_numbers.py --write`
  and checked by `python scripts/dossier_numbers.py` (and by tests/test_dossier_numbers.py). Never type a number by hand.
* [TEAM] marks text the team writes without AI (D1, verdicts, interpretation, D5 limits) — RED items.
* After the team opens the test period: update config.TEST_OPENED, run make_evidence.py, then --write here.
-->

# Pension Fund Evaluator Kazakhstan — Final dossier

Team: Sovetova Gauhar · Tasmagambetova Maira · Davletgildeyeva Vildana. Repository: [link] · commit [hash at submission].

## D1. Decision memo (1 page) — [TEAM]

To: [the named user from the Product Card — a Kazakhstan resident with pension savings in ENPF].

[TEAM: what to do with the rule, in plain words; every term glossed.]

| | Rule B1 | 100% ENPF/NBK |
|---|---|---|
| [TEAM picks the rows from the D3 table: volatility, real CAGR, max drawdown] | | |

Verdict: [TEAM]. Single biggest risk: [TEAM]. What would change our mind: [TEAM].

Usefulness test (F1, two sentences): [TEAM: who acts differently because of the result and what they do instead — or "nothing changes" and what the rule is then good for].

## D2. Rule Card and data (1 page)

**Frozen version:** `RULE_CARD.md`, rule `B1-v1` (config.RULE), tag `freeze-w13` on commit [TEAM: confirm — the tag is not set yet].
Rule in one line: once a year (from 2023-03) take the last 24 monthly returns of ENPF/NBK and the open private managers; covariance by Ledoit–Wolf (constant correlation); historical real mean per fund; choose the long-only weights with the lowest variance whose historical real mean is ≥ 0; if none exists, Do Nothing (stay as you are). Costs 0 / 0.1 / 0.5% per unit of one-way turnover.

**Data** (DATA.md): ENPF unit values (ENPF API, monthly, KZT), CPI (Bureau of National Statistics), NBK base rate (risk-free; the Product Card names a deposit rate — see PRODUCT_CARD.md note), USD/KZT (NBK, Strategy tab only). Pull date: 2026-11-18 (USD/KZT 2026-12-03). Months used: 2021-04 – 2026-08.

**What changed since GA2 and why** (DECISIONS.md):
- #43–#48 Strategy tab "Pension Advisor 2.0" — a calculator built on the updated rule card (`RULE_CARD_ADVISOR.md`); the research rule B1 and its evidence are unchanged.
- #49–#50 Fresh Series Drill: the frozen rule on an unseen file in one command (D4).
- #51 Forward ledger (D5). #52 bootstrap block-length sensitivity (D3). #53 Do Nothing explains that 100% NBK also fails the inflation filter. #54 one evidence function shared by the main series and the drill (main evidence byte-identical).
- [TEAM: confirm; add anything decided at the freeze, e.g. execution delay and rebalancing criterion, still open in #40.]

## D3. Evidence (3 pages)

<!-- BEGIN generated:window -->
Evaluation window: **2023-04 – 2026-08 (41 months)**, the same for the rule, every benchmark and every block below. Test period opened: **2026-12-11**.
<!-- END generated:window -->

**E1 Headline (Product Card: annualised volatility)**

<!-- BEGIN generated:e1 -->
| Portfolio | Volatility (headline) | Real CAGR | CAGR | Max drawdown | Sharpe ± SE | Share outside NBK | Transfers |
|---|---|---|---|---|---|---|---|
| Rule B1 (frozen) | 3.43% | 2.04% | 12.28% | -1.97% | -0.98 ± 0.55 | 41.5% | 2 |
| 100% ENPF/NBK | 4.02% | 0.71% | 10.81% | -1.97% | -1.15 ± 0.56 | 0.0% | 0 |
| Equal weight | 2.89% | 2.97% | 13.29% | -0.33% | -0.85 ± 0.55 | 77.2% | 4 |
| Minimum variance (GMV) | 3.17% | 2.54% | 12.82% | -1.00% | -0.91 ± 0.55 | 66.2% | 4 |

R8: volatility below the benchmark — True; real CAGR ≥ 0 — True. Decisions: 2023-03 → Do Nothing; 2024-03 → Do Nothing; 2025-03 → feasible; 2026-03 → feasible.
<!-- END generated:e1 -->

**E2 Is the difference distinguishable from zero?**

<!-- BEGIN generated:e2 -->
Sharpe difference (rule − benchmark) 0.17, 90% paired circular block bootstrap interval [-0.31; 0.66] (block 6, 2000 draws, seed 20261118, 41 months); p = 0.58; zero inside: True.
<!-- END generated:e2 -->

**E3 Costs**

<!-- BEGIN generated:e3 -->
| Cost per unit of one-way turnover | Volatility | Real CAGR | Sharpe | CAGR advantage |
|---|---|---|---|---|
| 0.0% | 3.43% | 2.04% | -0.98 | 1.46% |
| 0.1% | 3.43% | 2.01% | -0.99 | 1.42% |
| 0.5% | 3.44% | 1.85% | -1.03 | 1.25% |

Break-even cost: 3.40%.
<!-- END generated:e3 -->

**E4 Sub-windows**

<!-- BEGIN generated:e4 -->
| Window | Months | Vol rule | Vol benchmark | Sharpe difference |
|---|---|---|---|---|
| train (2023-04 – 2024-03) | 12 | 2.85% | 2.85% | 0.00 |
| validation (2024-04 – 2025-03) | 12 | 4.77% | 4.77% | 0.00 |
| test (2025-04 – 2026-08) | 17 | 2.85% | 4.37% | 0.30 |
| all (2023-04 – 2026-08) | 41 | 3.43% | 4.02% | 0.17 |
<!-- END generated:e4 -->

**E5 Neighbours (look-back 12 / 24 / 36, sample covariance)**

<!-- BEGIN generated:e5 -->
| Variant | Volatility | Real CAGR | Sharpe | Transfers |
|---|---|---|---|---|
| L12-ledoit_wolf | 2.89% | 3.41% | -0.71 | 3 |
| L24-ledoit_wolf | 3.43% | 2.04% | -0.98 | 2 |
| L36-ledoit_wolf | 3.77% | 1.77% | -0.96 | 1 |
| L24-sample | 3.41% | 2.22% | -0.94 | 2 |

Spread of Sharpe across look-backs: 0.27.
<!-- END generated:e5 -->

**E6 Windows and the test period**

<!-- BEGIN generated:e6 -->
Warm-up 2021-04 – 2023-03, train 2023-04 – 2024-03, validation 2024-04 – 2025-03, test 2025-04 – 2026-08; test opened: 2026-12-11.
<!-- END generated:e6 -->

**E7 Trials**

<!-- BEGIN generated:e7 -->
trials.csv: 20 rows = 4 configurations (B1-L12-ledoit_wolf, B1-L24-ledoit_wolf, B1-L24-sample, B1-L36-ledoit_wolf) × samples (test, train, validation), logged on 2026-11-27, 2026-12-11; trials_drill.csv (post-freeze drill runs): 0 rows. In-sample (train) Sharpe over 8 rows: best -1.56, median -1.56, spread (SD) 0.00; Sharpe expected from the best of that many noise rules: 0.00 — every configuration gave the same train result (Do Nothing at both train decisions), so there was nothing to pick between and no selection bias to correct.
<!-- END generated:e7 -->

**E8 Downside**

<!-- BEGIN generated:e8 -->
Historical 5% VaR and worst month, 2023-04 – 2026-08:

| | Worst month | VaR |
|---|---|---|
| Rule | -1.25% | -0.39% |
| 100% ENPF/NBK | -1.25% | -0.93% |
<!-- END generated:e8 -->

**Robustness of the Compare screen's intervals to the bootstrap block length**

<!-- BEGIN generated:sensitivity -->
M² vs ENPF/NBK, window 2021-10 – 2026-09: p after Holm by block length (months).

| Manager | M² | block 1 | block 3 | block 6 | block 12 |
|---|---|---|---|---|---|
| BCC | 2.05% | 0.80 | 0.58 | 0.56 | 0.29 |
| ALATAU | 2.20% | 0.80 | 0.58 | 0.56 | 0.29 |
| CENTRAS | 2.48% | 0.80 | 0.58 | 0.56 | 0.29 |
| HF | 2.64% | 0.39 | 0.34 | 0.18 | 0.29 |
| HGM | 2.00% | 0.80 | 0.58 | 0.56 | 0.29 |
<!-- END generated:sensitivity -->

Interpretation: [TEAM — one short paragraph per block; note that on train + validation B1 is Do Nothing at both decisions, so rule and benchmark coincide].

## D4. Fresh-data readiness (1 page)

**One command:** `python scripts/run_drill.py NEW.csv --with-tests` (≈ 1 s for the rule and evidence, ≈ 5 s with tests). Output in `evidence/drill/<file>/`: settings, data problems with line numbers, evidence table E1–E8, chart on the same window, result-card template.

**Input file contract** (DATA.md §10): one date column + price / unit-value columns (levels); `,` `;` or tab; decimal point or comma; UTF-8 or Windows-1251; daily, weekly or monthly. Settings that may change: price column, date format, the ENPF "dated the 1st" convention, the Do Nothing holding (column / ENPF-NBK / cash), inflation and risk-free sources. Nothing in the rule changes.

**Assumptions about frequency and dates:** month-end level = last observation in the calendar month; returns only between consecutive months; warm-up = first 24 monthly returns, then every month evaluated once (needs ≥ 36 aligned months, else DATA_MISSING); ambiguous slash dates read day-first unless `--date-format`.

**What we expect to break** (each one tested on `tests/fixtures/`): quarterly or annual data (refused), too-short series (DATA_MISSING), missing inflation (DATA_MISSING), a riskless Do Nothing holding (the rule then holds 100% cash — DECISIONS #50), duplicated or conflicting dates, negative prices, unparseable dates (logged with line numbers; `--strict` stops). [TEAM: add what the rehearsal showed.]

## D5. Limits and next steps (1 page) — [TEAM]

[TEAM: what the evidence cannot tell.]

**Forward ledger**

<!-- BEGIN generated:ledger -->
forward_ledger.csv: 1 rows, last data through 2026-09 (signal BCC=0.7317;CENTRAS=0.2662;HF=0.0021).
<!-- END generated:ledger -->

## D6. Appendices

`trials.csv`, `trials_drill.csv`, `AI_USE.md`, `DECISIONS.md`, `CONTRIBUTIONS.md`, `REUSE_CHANGES.md`, test report (`pytest -v > test_report.txt` at the submission commit), `annex/bootstrap_sensitivity.csv`, `forward_ledger.csv`.
