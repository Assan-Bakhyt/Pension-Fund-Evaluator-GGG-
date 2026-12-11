<!--
DOSSIER (Final brief §3: max 8 pages + appendices). Export: python scripts/export_dossier.py -> docs/dossier/DOSSIER.pdf.
* Numbers live ONLY inside "generated" blocks, refilled from evidence/ by `python scripts/dossier_numbers.py --write`
  and checked by `python scripts/dossier_numbers.py` and tests/test_dossier_numbers.py. Never type a number by hand.
* All prose written by Claude Code with the instructor's permission (AI_USE.md, 2026-12-11); the team must be able
  to explain every sentence and number orally.
-->

# Pension Fund Evaluator Kazakhstan — Final dossier

Team: Sovetova Gauhar · Tasmagambetova Maira · Davletgildeyeva Vildana. Repository: [link] · commit [hash at submission] · rule frozen at tag `freeze-w13`.

## D1. Decision memo

**To:** a Kazakhstan resident who keeps pension savings in ENPF and wonders whether moving part of them to private managers would make the savings calmer without losing to inflation (the user of our Product Card).

**What to do, in plain words.** Do not move your savings *because of this rule alone*. Our rule — "once a year, choose the mix of ENPF/NBK and private managers with the smallest ups and downs, among the mixes that kept up with inflation over the last two years" — did what it promised on the data we have: it was calmer than staying in ENPF/NBK and grew faster than prices. But the advantage comes from only two yearly decisions, and a difference this size could still be luck. If smaller swings matter to you, the rule tells you which mix had them; if you mainly care about growth, nothing in our evidence says you should change.

<!-- BEGIN generated:d1-table -->
Same months for both: 2023-04 – 2026-08.

| What it measures (plain words) | Rule B1 | Stay 100% in ENPF/NBK |
|---|---|---|
| How much the savings swing up and down in a typical year (volatility) | 3.43% | 4.02% |
| Growth a year after inflation (real CAGR) | 2.04% | 0.71% |
| Worst fall from a previous high (max drawdown) | -1.97% | -1.97% |
| Extra growth a year after transfer costs of 0.5% | 1.25% | — |
| Could the difference be luck? (90% interval of the Sharpe difference contains 0) | yes | — |
<!-- END generated:d1-table -->

*Volatility*: a measure of how much the value jumps around in a year; smaller is calmer. *Real*: after removing inflation. *Interval contains 0*: with this little data we cannot rule out that the true difference is zero.

**Verdict.** Both goals we set before seeing the results were met (calmer than ENPF/NBK, real growth ≥ 0), but the improvement is not distinguishable from luck.

**The single biggest risk.** Concentration and a short record: in 2025 and 2026 the rule moved *all* of the savings out of ENPF/NBK into three private managers, and the whole advantage was earned in those 17 months. One bad year at one of those managers would matter much more than in ENPF/NBK.

**What would change our mind.** (1) If the forward ledger shows the rule's choice of managers doing worse than ENPF/NBK over the next year, we would say the 2025–2026 result was luck. (2) If, with more months, the interval no longer contained zero, we would recommend the rule more firmly. (3) If inflation rose so that no mix kept up with it, the rule would stop moving money — and would also *not move it back* to ENPF/NBK ("Do Nothing" keeps whatever you hold); a saver must know that.

**Usefulness test (F1).** A saver who keeps everything in ENPF/NBK and wants smaller swings would act differently: they would move their savings to the mix of private managers the rule names each March. A saver who cares mainly about growth would not change anything, because the rule did not raise the reward per unit of risk by more than luck can explain — its value is lowering risk without giving up real growth.

## D2. Rule Card and data

**Frozen version:** `RULE_CARD.md`, rule `B1-v1`, tag `freeze-w13` (2026-12-11, DECISIONS #55). Any later change is declared in DECISIONS.md and counted as a trial.
Rule in one line: once a year (decisions every March from 2023) take the last 24 monthly returns of ENPF/NBK and the open private managers; estimate risk with the Ledoit–Wolf covariance (constant correlation) and the expected real return with the historical real mean; choose the long-only weights with the lowest variance whose expected real return is ≥ 0; if none exists, Do Nothing. Weights are held from the next month and drift until the next decision. Costs 0 / 0.1 / 0.5% per unit of one-way turnover.

**Data** (DATA.md): ENPF unit values (ENPF API, monthly, KZT, net of manager fees); CPI (Bureau of National Statistics); NBK base rate as the risk-free rate (the Product Card names a deposit rate — instructor feedback F1 excludes deposits, DECISIONS #37). Pull date 2026-11-18 (USD/KZT 2026-12-03, Strategy tab only). Months used: 2021-04 – 2026-08 (warm-up 2021-04 – 2023-03).

**What changed since GA2 and why** (DECISIONS.md):
- #43–#48 Strategy tab "Pension Advisor 2.0", a calculator built on the updated rule card (`RULE_CARD_ADVISOR.md`). The research rule B1 is unchanged.
- #49–#50, #54 Fresh Series Drill: the frozen rule on an unseen file in one command (D4); one evidence function for both.
- #51 forward ledger (D5); #52 bootstrap block-length check (D3); #53 "Do Nothing" now says that 100% ENPF/NBK also fails the inflation filter.
- #58–#60 (after the freeze, product only — B1, its settings and `evidence/` unchanged, no trial row): the Personalized Strategy ("My strategy") built on the same estimates; one Strategy page with sub-sections My strategy / Compare yourself / Rule B1. #61–#64 records and documents (ASSUMPTIONS.md, LIMITATIONS.md).
- #55 freeze: the two settings left open at GA2 (execution delay, rebalancing threshold) were fixed at the values always used (0 months; rebalance on any change), so no number moved. #56 E4 shows the test window once opened. #57 test period opened once, 2026-12-11.

## D3. Evidence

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

Reading: the rule is calmer and grows faster after inflation than ENPF/NBK, so both R8 goals are met. Equal weight and minimum variance *without* the inflation filter were calmer still, so the filter itself is not shown to add value. Every Sharpe ratio is negative because on average the NBK base rate was higher than every portfolio's return; only the difference between them is informative.

**E2 Is the difference distinguishable from zero?**

<!-- BEGIN generated:e2 -->
Sharpe difference (rule − benchmark) 0.17, 90% paired circular block bootstrap interval [-0.31; 0.66] (block 6, 2000 draws, seed 20261118, 41 months); p = 0.58; zero inside: True.
<!-- END generated:e2 -->

Reading: the interval contains zero, so we do not claim the rule is better on a risk-adjusted basis — only that the data are consistent with it.

**E3 Costs**

<!-- BEGIN generated:e3 -->
| Cost per unit of one-way turnover | Volatility | Real CAGR | Sharpe | CAGR advantage |
|---|---|---|---|---|
| 0.0% | 3.43% | 2.04% | -0.98 | 1.46% |
| 0.1% | 3.43% | 2.01% | -0.99 | 1.42% |
| 0.5% | 3.44% | 1.85% | -1.03 | 1.25% |

Break-even cost: 3.40%.
<!-- END generated:e3 -->

Reading: the rule moves money only twice, so costs barely matter; transfers would have to cost about the break-even level per unit of turnover to erase the advantage, far above any fee we found.

**E4 Sub-windows**

<!-- BEGIN generated:e4 -->
| Window | Months | Vol rule | Vol benchmark | Sharpe difference |
|---|---|---|---|---|
| train (2023-04 – 2024-03) | 12 | 2.85% | 2.85% | 0.00 |
| validation (2024-04 – 2025-03) | 12 | 4.77% | 4.77% | 0.00 |
| test (2025-04 – 2026-08) | 17 | 2.85% | 4.37% | 0.30 |
| all (2023-04 – 2026-08) | 41 | 3.43% | 4.02% | 0.17 |
<!-- END generated:e4 -->

Reading: on train and validation the rule *was* the benchmark (Do Nothing at both decisions), so it cannot have lost there; the whole difference comes from the test months. That is honest out-of-sample evidence, but it is one window, not several.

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

Reading: a plateau, not a spike — every variant is calmer than ENPF/NBK and positive after inflation; the chosen 24 months is not the best variant, so it was not picked for its result.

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

Reading: the worst month is the same for both (it happened while the rule still held ENPF/NBK); in a typical bad month (5% VaR) the rule lost less.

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

Reading: whatever block length is used, no private manager is distinguishable from ENPF/NBK after correcting for testing several managers at once (Holm); the screen's conclusion does not depend on our choice of 6 months.

## D4. Fresh-data readiness

**One command:** `python scripts/run_drill.py NEW.csv --with-tests`. It writes `evidence/drill/<file>/`: settings (every input, flag, source and the file's fingerprint), data problems with line numbers, the evidence table E1–E8, a chart on the same window as the table, and a result-card template. Drill runs are logged in `trials_drill.csv`, marked post-freeze.

**Input file contract** (DATA.md §10): one date column and one or more price / unit-value columns (levels, not returns); separator `,` `;` or tab; decimal point or comma; UTF-8 or Windows-1251; daily, weekly or monthly. What may be set on the command line: the price column, the date format, the ENPF "value dated the 1st = end of previous month" convention, the Do Nothing holding (a column of the file, ENPF/NBK, or cash), and the inflation and risk-free sources. Nothing in the rule can be changed.

**Assumptions about frequency and dates:** the level of a month is the last observation dated in that calendar month; a return exists only between two consecutive months (a gap is never bridged); the first 24 monthly returns are the warm-up and every later month is evaluated once, so at least 36 aligned months are needed; slash dates are read day-first unless a format is given.

**Rehearsal (2026-12-11, not logged as trials):** an unseen series — the official USD/KZT rate as a Yahoo-style daily file from 2019, with one missing value and one duplicated day planted. The run took under five seconds including the tests, reported both problems with their line numbers, compared against ENPF/NBK on the same months, and the rule chose Do Nothing (held ENPF/NBK) throughout. The same file made quarterly was refused, and a two-year extract stopped with "not enough months" (DATA_MISSING) instead of a shortened rule.

**What we expect to break:** quarterly or annual data (refused, by design); series shorter than three years (DATA_MISSING); no inflation for the file's dates (DATA_MISSING unless an assumption is given and stated); a riskless Do Nothing holding such as cash — the minimum-variance rule then always holds 100% cash (DECISIONS #50); prices that are already returns, or a currency other than KZT (the real-return filter uses Kazakh CPI) — the run cannot detect these, so the settings must say what the file is.

## D5. Limits and next steps

**What the evidence cannot tell.**
- *Whether the advantage is skill or luck:* two active decisions and 17 months; the Sharpe interval contains zero.
- *Whether the inflation filter helps:* the same minimum-variance idea without the filter, and plain equal weights, were calmer on the same window.
- *How the rule behaves in a new inflation spike:* in such years it stops moving money, and "Do Nothing" keeps the current mix — it does not bring the savings back to ENPF/NBK.
- *Real-world frictions:* we assume the transfer happens the month after the decision and costs nothing; in practice transfers take time and the law limits how often a saver can change manager.
- *Data:* unit values are taken as net of fees (to be confirmed against ENPF's method); most legal facts in the register are not yet verified; Halyk Global Markets is excluded from the whole history (survivorship) and Tansar has too little data to be held.
- *Diversification:* after 2025-03 the rule held no ENPF/NBK at all; risk across managers was measured only from two years of their own history.

- *Personalized Strategy:* its parameters are model assumptions (ASSUMPTIONS.md). In the T-15 check (`annex/personal_sensitivity.csv`, five control clients, 16 variants each) the decision never changed (DS = 1.00) because 100% ENPF/NBK fails the inflation filter in every variant; weights moved mainly with the 40% cap per manager (PWD up to 0.55).
- Full list: LIMITATIONS.md.

**Next steps.** Add a line to the forward ledger every time ENPF publishes a new month (`python scripts/forward_ledger.py --append`); re-check E2 when another year of data exists; ask ENPF to confirm the fee treatment; verify the legal facts in `config/pension_rules.yaml`.

**Forward ledger**

<!-- BEGIN generated:ledger -->
forward_ledger.csv: 1 row, last data through 2026-09 (signal BCC=0.7317;CENTRAS=0.2662;HF=0.0021).
<!-- END generated:ledger -->

The ledger records, before the next month is known, what the frozen rule says on the latest data (signal) and what it holds under the yearly schedule (position), with the commit that produced it. It is evidence of discipline, not of skill: it does not matter whether the rule turns out right.

## D6. Appendices

`trials.csv`, `trials_drill.csv`, `AI_USE.md`, `DECISIONS.md`, `CONTRIBUTIONS.md`, `REUSE_CHANGES.md`, test report `docs/dossier/test_report.txt`, `annex/bootstrap_sensitivity.csv`, `annex/personal_sensitivity.csv`, `ASSUMPTIONS.md`, `LIMITATIONS.md`, `forward_ledger.csv`, `docs/TOY_EXAMPLE.md`, `docs/CANARY.md`.
