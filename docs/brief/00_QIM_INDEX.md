---
doc_id: QIM_INDEX
title: "QIM course project — index and cross-document analysis"
course: Quantitative Investment Management (QIM), KBTU Business School, Fall 2026
files:
  - QIM_Group_Assignment_1.md      # GA1, 20 pts, Weeks 4–8
  - QIM_Group_Assignment_2_Rule_Desk.md  # GA2, 20 pts, Weeks 11–14
  - QIM_Final_Project.md           # Final, 40 pts, Week 15
read_order: "Read this index first, then the brief for the current phase. Source briefs override this index if they conflict."
nature: "Converter's synthesis. Facts are taken from the three briefs; items marked (inference) are analysis."
---

# QIM course project — index and cross-document analysis

## 1. The big picture

The three documents describe **one continuous project in one repository**, built by the **same team (≤3 students)**:

```
GA1 (20 pts, Wk 4–8)      → a local investment app answering ONE user question with ONE headline number
   │                         (data / core / tests / screen; honesty panel; offline mode)
   ▼
GA2 (20 pts, Wk 11–14)    → adds a "Rule Lab": a backtested rule + honest evidence pack E1–E8
   │                         (lagged signal, costs, error bars, trial ledger, freeze at freeze-w13)
   ▼
Final (40 pts, Wk 15)     → dossier (≤8 pp) + Fresh Series Drill on unseen data (45 min)
                             + individual oral defence without a computer
```

**Unifying philosophy across all three:** marks go to **verifiable honesty**, not to impressive results. Recurring phrases: "prove its numbers are right", "a sceptic would sign", "penalised for pretending", "an honest discussion of a result that did not work out does earn credit".

## 2. Points map

| Component | Pts | Type |
|---|---|---|
| GA1 | 20 | Group (individual marks **may differ** after demo questions) |
| GA2 | 20 | Group (**no** individual multiplier) |
| Quiz 2 (Week 14, RED) | 10 | Individual — mentioned in GA2/Final, no separate brief |
| Final F1–F5 | 32 | Team |
| Final F6 | 8 | Individual (capped at 4 if member can't explain core) |
| **Total visible** | **90** | Remaining weight (e.g. a Quiz 1 or other items) is **not stated** in these documents (inference) |

## 3. Unified timeline

| Week | Event | Source |
|---|---|---|
| 4 | GA1 released; Week 4 X-Ray starter code | GA1 |
| 5 | GA1 Milestone 1: team, track + twist, `PRODUCT_CARD.md`, data contract (feedback ≤48 h) | GA1 |
| 7 | GA1 Milestone 2: core + tests, one hand-calc test live (ungraded) | GA1 |
| after 8 | GA1 final submission + 10-min demo (date on Teams) | GA1 |
| 9–10 | *(not covered by these briefs; Week 9 = optimisation/frontier, Weeks 10–12 = signals/backtests per GA1 §1.2)* | GA1 |
| 11 | GA2 released; **G0**: Rule Card v1, first `trials.csv` line, canary passing | GA2 |
| 12 | **G1**: Rule Card revised; gross-vs-net plan (miss → B1 capped) | GA2 |
| 13 | **G2 freeze** `freeze-w13` (miss → B3 capped); **forward ledger starts** | GA2, Final |
| 14 | **GA2 due**; **Quiz 2** | GA2, Final |
| 15 − 48 h | **Dossier + repo hash** | Final |
| 15 | Fresh Series Drill + individual defence | Final |

## 4. Cumulative repository contents (by the Final)

| Artifact | Introduced | Notes |
|---|---|---|
| `README.md` (one-command run + tests) | GA1 | Must work on a clean laptop/clone |
| `PRODUCT_CARD.md` | GA1 | |
| `DATA.md` | GA1 | Source, ticker, currency, frequency, adjusted, pull date, official cross-check ×2 dates |
| `data.py` + `data/raw/` | GA1 | Raw files immutable, offline fallback |
| `core.py`/`core.R` → `src/` | GA1 → GA2 | Pure functions; estimation separate from display |
| `tests/` | GA1 → GA2 | ≥8 known-answer (≥3 hand-calc) → + toy test, canary, cost & drawdown tests |
| `app.py`/`app.R` + **Rule Lab** page | GA1 → GA2 | No calculations in screen code |
| `NOTE.pdf` (≤3 pp) | GA1 | |
| `RULE_CARD.md` (R1–R8) | GA2 | Frozen at `freeze-w13` |
| `trials.csv` | GA2 | Append-only, never delete a line |
| `evidence/` (script-generated) | GA2 | E1–E8 |
| `RESULT_CARD.md` | GA2 | |
| `REUSE_CHANGES.md` | GA2 | |
| `forward_ledger.csv` | Final (from Wk 13) | date, data through, signal, position, commit hash |
| `DOSSIER.pdf` (≤8 pp + appendices) | Final | D1–D6 |
| `AI_USE.md`, `DECISIONS.md`, `CONTRIBUTIONS.md` | GA1 (maintained throughout) | Dated, specific entries |

## 5. Rules that hold across ALL phases (agent guardrails)

1. **Separation:** formulas only in pure core functions; the UI never computes returns.
2. **One command** to run the app and one to run the tests; must work on a **clean clone**.
3. **No secrets** in the repo (`.env` + `.gitignore`).
4. **Every displayed number must be reproducible** from raw data / script output; nothing typed by hand; no hard-coded numbers (Final F4).
5. **Honesty disclosures**: source, pull date, currency, window, frequency, "historical, not a forecast" (GA1) → plus trial count, costs, test-opened date (GA2/Final).
6. **AI traffic light:** GREEN = scaffolding/plots/README; YELLOW = analysis drafts and agent code only after students' own hand-computed expected values exist; **RED = anything students must explain orally** (demo answers, toy example, canary explanation, Rule Card R3–R5, verdict and limits wording, explanations of evidence numbers, D1 memo and D5 limits paragraphs). **An agent must not author RED items** — it may only explain concepts so students can write them themselves.
7. **Disclose AI use** in `AI_USE.md`; undisclosed use / fabricated data / hidden test-period openings → academic-integrity procedure.

## 6. Critical analysis — tensions, gaps and risks

### 6.1 Internal tensions between documents
- **Scope flip.** GA1 explicitly puts "trading signals and backtests" **out of scope**; GA2 is entirely about a backtested rule in the **same repo**. Safe handling (inference): keep GA1 deliverable rule-free, add GA2 on branch/tag `ga2`, document the boundary in `REUSE_CHANGES.md`.
- **Track choice in GA1 constrains GA2.** GA2's rule "belongs to your product". Tracks that naturally extend to a rule (e.g. #3 Rebalancing → rebalancing threshold; #1/#7 → savings rule; #4/#6 → trend filter on the analysed asset) make GA2 easier. GA2 does allow switching asset if the Rule Card justifies it.
- **Individual assessment differs by phase:** GA1 allows individual marks within a team; GA2 explicitly does not; Final F6 is fully individual. Contribution evidence matters in GA1 and Final, much less in GA2.

### 6.2 Gaps — referenced but not provided
- Syllabus sections §6.2, §6.5, §7, §9.2–9.6 and the integrity section number.
- **Week 11 formula** for the expected best Sharpe of N noise rules (E7).
- Exact method for the **Sharpe standard error** and the **paired analytical interval** (E1/E2).
- Definition of **turnover per year**, **time in market**, **number of switches** for non-binary positions.
- All concrete dates (only weeks), GA2 late rule, Final pass mark ("[confirm against syllabus]").

### 6.3 Highest-impact risks (inference, ranked by points at stake)
1. **Look-ahead bias in the GA2 core** → canary fails → B2 + B3 capped at half (up to −5.5 pts), and it propagates to Final F2/F5.
2. **Missing the `freeze-w13` tag** → B3 (6 pts) capped; also weakens Final F1/F2.
3. **App doesn't run from README on a clean machine** → GA1 Practical = 0; Final F4 hit.
4. **A member who can't explain the core** → that member's F6 capped at 4/8; GA1 demo marks may differ.
5. **Pipeline not parameterised** → Fresh Series Drill step 1 (3 pts) lost; manual edits are penalised.
6. **Mismatch between product numbers and evidence table** → B4 capped.
7. **Untracked trials / test period opened more than once without declaration** → B3/F2 rigour and an integrity issue.

### 6.4 Design recommendations that pay off across all three phases (inference)
- From GA1 onward: config-driven data loading (path, columns, frequency, currency), explicit input-validation with a logged "data problems" report, and a risk-free series already in `DATA.md`.
- A single `make`/script entry point that regenerates **all** displayed numbers and `evidence/`, and appends to `trials.csv` automatically.
- Tests on synthetic, labelled data independent of the main series, so they pass on any fresh CSV.
- Treat RED items as a study list for the oral parts: hand-computation of signal → position → return; why best-of-N overstates Sharpe; what the Sharpe SE implies for the verdict; the canary logic.

## 7. Key reference values to keep at hand

| Item | Value | Source |
|---|---|---|
| MA-10 rule, US market 1927–2026 monthly: Sharpe | ≈ 0.55 vs 0.45 B&H | GA2 |
| Max drawdown | ≈ −43% vs −84% | GA2 |
| Sharpe difference | +0.10, interval ≈ [−0.07, +0.30] | GA2 |
| Look-ahead alarm | Sharpe > 1.2 on that data | GA2 |
| USD/KZT on Yahoo pre-Feb 2014 | ≈ 183 ₸ vs official ≈ 155 ₸ (data-quality example) | GA1 |
| Tenge float 20 Aug 2015 | 188 → 255 ₸/USD in one day | GA1 |
| BTC Nov 2021 → Nov 2022 | −76.6% | GA1 |
| GLD 2025 | +63.7% | GA1 |
| Enron end-2000 | 62% of employees' 401(k) in Enron stock | GA1 |
