---
doc_id: GA2_MUST_HAVE
title: "GA2 must-haves — instructor feedback from the GA1 defence + GA2 brief requirements"
project: Pension Fund Evaluator (QIM, KBTU, Fall 2026)
status: BINDING for Group Assignment 2 (due this week, Week 14)
precedence: |
  1. QIM_Group_Assignment_2_Rule_Desk.md (official brief, defines the 20 points)
  2. THIS FILE: instructor feedback from the GA1 defence (mandatory; must appear in GA2)
  3. 02_CLAUDE_CODE_PROMPT_GA2_RULE_DESK.md, 03_..._FRONTEND_UI_v2_market_portal.md
  4. 01_PENSION_FUND_EVALUATOR_MASTER_CONTEXT.md
  Where this file conflicts with 3 or 4, this file wins. It never relaxes the brief's honesty rules.
related_docs: [00_QIM_INDEX.md, QIM_Group_Assignment_1.md, QIM_Group_Assignment_2_Rule_Desk.md, QIM_Final_Project.md]
---

# GA2 must-haves — instructor feedback + brief

## 0. Why this file exists

During the **GA1 defence** the instructor gave seven remarks about the product. GA2 is built **on the same product** (the brief: "Assignment 1 product → Assignment 2 adds the Rule Lab"). The brief also requires `REUSE_CHANGES.md` to state **"Changed after feedback: … (why)"**. The Final then marks "what you added or repaired after feedback". So:

> **Every remark below must be visibly implemented in the GA2 submission and documented in `REUSE_CHANGES.md` and `DECISIONS.md`.** This sits on top of everything the GA2 brief requires (§3), never instead of it.

An earlier chat produced a list of proposed improvements. §4 sorts it into **MUST / SHOULD / LATER / DROP** against the instructor's remarks and this week's deadline.

---

## 1. Instructor feedback — requirements (MUST)

Each remark is given verbatim (Russian), then its interpretation, the requirement, acceptance criteria, and open points.

### F1. «не сравнивать с депозитами» — do not compare with deposits
- **Requirement:** remove the **KZT deposit** as a comparison series/benchmark from **every** user-facing view: Overview, charts, tables, the "what 1 mln ₸ became" card, the ticker, and the Rule Lab benchmark.
- **Comparison set from now on:** the selected **private manager(s) (IPMs) vs ENPF/NBK**. ENPF/NBK is the benchmark.
- **Not affected:**
  - The **risk-free rate** used inside Sharpe/M², and the return of the "out"/cash position in the GA2 backtest (brief B2: "cash earns the risk-free rate"), stay. They are technical inputs, not a deposit comparison. Use a documented risk-free proxy, **not** a bank deposit rate (master context §4.3).
  - **Inflation (CPI)** stays, for real returns and a "keep pace with prices" reference line. CPI is not a deposit.
- **Acceptance:**
  - a grep of UI code and copy for "deposit/депозит" finds no comparison series;
  - the deposit dataset may remain in `data/raw/` (raw files are never deleted) but is not loaded into views;
  - `DECISIONS.md` and `REUSE_CHANGES.md` record the change with the reason "instructor feedback, GA1 defence".
- **This overrides:** master context §2–§5 (deposit benchmark) and frontend v2 (the deposit series colour, the Overview "became" card, the ticker deposit rate).

### F2. «сразу сделать график, который он показывал (со сравнением доходностей)» — put the return-comparison chart on the first screen
- **Requirement:** the **first thing the user sees** on the Overview, above the fold, is the **return-comparison chart** the instructor showed during the defence.
- **Open point (must be resolved by the team):** the exact chart is not documented. The team must put a sketch, screenshot or description in `docs/design-refs/professor_chart.*` and confirm it.
- **Default until confirmed:**
  - an interactive comparison of **returns of all IPMs vs ENPF/NBK** over the selected window;
  - tabs **Cumulative growth (line)** and **Annual returns by year (grouped bars)**;
  - ENPF/NBK emphasised; the selected manager highlighted;
  - window and "as of" printed on the chart.
- **Acceptance:**
  - the chart renders on first load without any user action;
  - all values come from the core;
  - the team confirms it matches what the instructor showed (note it in `DECISIONS.md`).

### F3. «Нужно, чтобы юзеру было удобно и понятно» — easy and understandable for users
- **Requirements:**
  - **Plain language first, jargon second.** Every metric has a one-sentence everyday explanation and a tooltip with the formula.
  - **Guided first screen:** three steps — "1) Choose a manager → 2) Enter your savings → 3) See the comparison". Sensible defaults, so the page works with zero input.
  - **One main answer per page** in a sentence, generated from core outputs (template text, not hand-typed numbers). Example: *"Over {window}, {manager} earned {x} pp a year {more/less} than ENPF/NBK at the same level of risk."*
  - Advanced metrics live behind a **"For specialists"** section, collapsed by default.
  - **Amounts in tenge**, not only percentages, wherever possible ("your 5 000 000 ₸ …").
- **Acceptance:** a person outside the course can say, after 60 seconds on the Overview, which option did better over the window and how risky it was. Ask one non-finance friend and record the result in `DECISIONS.md`.

### F4. «Рассказать юзеру про риск» — explain risk to the user
- **Requirement:** a dedicated **"Risk, in plain words"** block (Overview summary + Risk page) that translates every risk number into tenge and time, from core outputs:
  - **Worst fall:** "At the worst point, {savings} ₸ would have dropped to {X} ₸ (−{d}%), from {peak month} to {trough month}."
  - **Recovery time:** "It took {n} months to get back to the previous high." (or "not yet recovered")
  - **Typical yearly swing (volatility):** "In a typical year returns moved about ±{σ} around the average."
  - **Worst month / 5% VaR:** "In 1 month out of 20, the loss was {v}% or worse."
  - **Real return vs inflation:** "After inflation, the money grew/shrank by {r}% a year."
  - **Reliability of the difference:** an interval and a plain reading — "the difference is within the range that chance alone could produce" / "the difference is larger than chance alone would typically produce". Never "proves". With 5 managers compared at once, apply a **multiple-comparisons adjustment** (e.g. Holm or Bonferroni, documented).
  - Also: **rolling 12-month return** (better all the time, or only in one year?) and **rolling 12-month volatility** (when risk was highest, e.g. 2022).
- **Acceptance:** each sentence's numbers equal the metrics table, and the risk block exists on the Overview and on the Risk page.

### F5. «нужен форкаст» — a forecast is required
- **Requirement:** a **Forecast** page that projects the user's pension savings forward to retirement under each option (ENPF/NBK vs selected IPM).
- **Method (defensible, simple, documented in `docs/METHODS.md`):** Monte Carlo with **N = 10 000** paths and a fixed seed.
  - Returns drawn by **(block) bootstrap of historical monthly returns**, or a stated parametric model (mean, volatility from the data).
  - Plus **monthly contributions** (salary × contribution rate, configurable; default per current law, source in `DATA.md`).
  - Horizon = retirement age − current age.
  - Output: **fan chart** and a percentile table **P5 / P25 / median / P75 / P95** in ₸, nominal and real (inflation-adjusted), plus "total contributions vs investment growth".
- **Honesty (non-negotiable, brief §6):**
  - label the page **`SCENARIO — NOT A FORECAST GUARANTEE`**;
  - wording: "in 90% of simulated scenarios the balance ends between X and Y ₸", never "with 90% probability you will have";
  - list the assumptions on the page (return model, inflation, contributions, no fees changes, no transfer restrictions modelled beyond …);
  - the forecast is **not** part of the GA2 evidence pack and must not be used to support the rule's verdict.
- **Note:** GA1 listed "return forecasts" as out of scope. The instructor has now asked for one. It is added as a **clearly separated, assumption-labelled module**. Record that in `DECISIONS.md` ("instructor feedback, GA1 defence").
- **Pension realism:** do not imply that all contributions can be moved to an IPM. Model only the **eligible amount** if the team has a sourced rule; otherwise state the simplification.
- **Acceptance:**
  - same inputs and seed → same percentiles (test);
  - with zero volatility and a constant return, the median equals the closed-form future value of an annuity plus the lump sum (known-answer test);
  - contributions are counted once.

### F6. «от нынешнего момента нужно смотреть, а не от предыдущего» — look from now forward, not from a past date
- **Interpretation (team to confirm):** the product currently answers "if you had invested in {past date}, what would you have now?". The instructor wants the user's perspective **anchored at today**: "I have {savings} ₸ now — what does this mean for me from here?"
- **Requirements:**
  1. **Default window = trailing, ending at the latest available month.** Presets: Last 1Y / 3Y / 5Y / Max, all ending "as of {latest month}". A custom start date is optional.
  2. **The user's current savings are the starting point** of the Forecast (F5) and of the tenge statements ("your {savings} ₸ today").
  3. **Rule Lab "Today" card:** "As of {latest month}, the frozen rule says: **{signal} → hold {position} next month**." This is computed by the core from data up to the latest month. It is the natural link to the Final's **forward ledger** (`forward_ledger.csv`: date, data_through, signal, position, commit_hash). Start the ledger at the freeze.
- **Acceptance:**
  - the latest data month is shown on every page;
  - the default views end at it;
  - the "Today" signal matches the last row of the backtest positions (test).

### F7. «показать во что инвестируют портфели» — show what the portfolios invest in
- **Requirement:** a **Portfolio composition** view for ENPF/NBK and each IPM:
  - asset-class structure (e.g. government securities, corporate bonds, equities, deposits/cash, foreign assets, other);
  - share in **KZT vs foreign currency** where disclosed;
  - **as of {date}** for every chart;
  - optionally, how the structure changed over time.
- **Data:** only **official disclosures** (ENPF statistics on pension asset structure, IPM reports, ARDFM). Save the raw files with source and pull date in `data/raw/`, document them in `DATA.md`, and map categories transparently (a category mapping table in `DATA.md` when sources label things differently). **Never fabricate or estimate missing shares.** If a manager's data is missing, show "not disclosed / not collected" for it.
- **Link to risk (F4):** one plain sentence per option, e.g. "{x}% in foreign-currency assets → returns are affected by the USD/KZT rate". State only what the data show; no causal claims beyond that.
- **Acceptance:**
  - every number traces to a raw file;
  - shares sum to 100% (or the remainder is shown as "other / unclassified");
  - there is an "as of" label.

---

## 2. How the feedback must appear in the GA2 files

| File | What to add |
|---|---|
| `REUSE_CHANGES.md` | Under **"Changed after feedback"**: F1–F7, each with what changed, where (file/page), and why (instructor, GA1 defence, date). Under "Dropped": the deposit comparison (F1). |
| `DECISIONS.md` | Dated entries: deposit removal; the confirmed chart (F2); interpretation of F6; forecast method and assumptions (F5); data sources and category mapping for composition (F7); multiple-comparison method (F4). |
| `DATA.md` | New series: portfolio composition (F7), contribution rate (F5), CPI (F4/F5); each with source, pull date, frequency, official cross-check. Deposit series marked "not used in views since GA2 (instructor feedback)". |
| `docs/METHODS.md` | Formulas: recovery time, rolling metrics, VaR/CVaR, Monte Carlo, contributions, real conversion, multiple-comparison adjustment, M² bootstrap interval. |
| `AI_USE.md` | Every agent task done for F1–F7. |
| `tests/` | New known-answer tests for recovery time, the forecast (zero-vol case + determinism), composition sums, and the "Today" signal = last backtest position. |

---

## 3. GA2 brief requirements — still mandatory (summary; details in `QIM_Group_Assignment_2_Rule_Desk.md` and `02_CLAUDE_CODE_PROMPT_GA2_RULE_DESK.md`)

**Rule and timing**
- `RULE_CARD.md` with **R1–R8**; R3–R5 and R8 are written by the team (**RED**); R8 is committed **before** results; frozen with tag **`freeze-w13`** (by the team).
- **Position = lagged signal.** The cash/"out" position earns the **risk-free rate**.

**Rule design given F1/F6** (team decides; RED)
- The rule's natural form for this product is a **switch between ENPF/NBK and an IPM** (or partial allocation), decided monthly from information up to *t*. The out-position is then ENPF/NBK; if it is cash, it earns the documented risk-free rate (not a deposit).
- Real pension transfers are restricted, so the rule's decision frequency and costs must reflect reality, or the rule is labelled **HYPOTHETICAL**.

**Tests (one command)**
- Hand-computed toy test (team's numbers).
- **Canary (look-ahead)** test.
- Known-answer tests for **costs** and **drawdown**.
- Plus the new tests in §2.

**Evidence E1–E8, script-generated, same window for rule and benchmark**
- **E1:** CAGR, volatility, **Sharpe ± SE**, MDD, time in market, switches, turnover/yr.
- **E2:** paired Sharpe difference with interval; is zero inside?
- **E3:** ≥ 3 cost levels + break-even.
- **E4:** ≥ 3 start dates/subperiods.
- **E5:** neighbours ± 1/± 2.
- **E6:** train/val/test, test opened once (by the team).
- **E7:** trial count, best/median, expected best-of-N noise Sharpe.
- **E8:** worst month + 5% VaR.

**Records**
- `trials.csv` (exact header, append-only, every run).
- `RESULT_CARD.md` (verdict and limits written by the team; **RED**).
- `REUSE_CHANGES.md`, `AI_USE.md`, `DECISIONS.md`, `CONTRIBUTIONS.md`.

**Product**
- **Rule Lab** inside the GA1 product, one command: rule vs benchmark, window, **trial counter**, **costs toggle**, **verdict text**, honesty panel.
- Product numbers = evidence table.

**Caps to avoid**
- Canary fails → B2 + B3 halved.
- Product ≠ evidence → B4 halved.
- Generic `AI_USE.md` → B5 halved.
- Missed G1 → B1 halved; missed G2 freeze → B3 halved.

**Honest words**
- No "proves" / "beats" without the interval.
- No ratio without SE or interval.
- Limits are always stated.

---

## 4. Triage of the earlier "proposed improvements" list

The list came from a previous chat. It does **not** contain F1, F2, F6 or F7, and it **contradicts F1** in one place (deposit). The classification below follows the instructor's remarks and the deadline.

### MUST (directly required by F1–F7 or by the brief)
| Proposed item | Maps to | Note |
|---|---|---|
| Choose manager, compare with ENPF | F2, brief | Keep |
| Enter savings in ₸ | F3, F6 | Starting point "today" |
| Choose analysis period (start/end dates) | F6 | **Default = trailing window ending at the latest month**; custom dates secondary |
| Salary, age, years to retirement, 10% contributions | F5 | Rate configurable, sourced; "eligible amount" caveat |
| M² vs ENPF "X% a year better/worse at the same risk" | F3 | Main answer sentence |
| "Reliable" vs "could be luck" label (t-stat) | F4, brief §6 | Use the **interval** + a plain reading; avoid binary "reliable"; apply the multiple-comparison adjustment |
| M² ± interval (bootstrap) | F4, brief "error bars" | Keep |
| Real M² (inflation-adjusted) | F4 | Keep |
| Growth chart of manager vs ENPF by month | F2 | **Without the deposit line** |
| Worst fall: peak, trough, depth | F4 | In ₸ and dates |
| Rolling 12M return | F4 | Keep |
| Rolling 12M volatility (2022) | F4 | Keep |
| Recovery time after a fall | F4 | Keep |
| Monte Carlo range to retirement | F5 | Wording "in 90% of simulated scenarios…" |
| All managers: table + return-vs-risk chart | F2, F3 | Likely part of "the chart he showed" |
| Multiple-comparison adjustment (5 managers) | F4, brief §6 | Holm/Bonferroni, documented |
| Honesty panel (window, dropped months, offline, sources) | GA1/GA2 | Keep; add "as of" (F6) |
| "Data updated: {date}" | F6 | Shown on every page |

### SHOULD (valuable, do if MUST is done)
| Item | Note |
|---|---|
| Slider 0–100% transfer share: result in ₸, mixed risk, diversification gain | Label **HYPOTHETICAL**; weighted returns computed in the core; respects transfer restrictions in the wording |
| "Without 2022" toggle | Every such variant is a **trial** if it touches the rule evidence → log it in `trials.csv` |
| Beta before/after 2022 | Benchmark-relative (vs ENPF/NBK), named as such |
| VaR/CVaR, skewness, kurtosis | In "For specialists" |
| Sharpe ± SE, Sortino, Calmar, beta, alpha, R², TE, IR, hit rate, ρ₁ table | In "For specialists"; show `—` where data are too short |

### LATER (after GA2; not this week)
| Item | Why |
|---|---|
| KZT / USD currency switch | Needs an FX series, conversion logic and tests; pensions are held in KZT; adds confusion and risk this week |
| Multi-factor betas (KASE, USD/KZT, bonds) | New datasets + regression design; out of GA2 scope; high data risk |
| "Show minimum-risk share" button | Optimisation (GA1 Week 9 topic); fine later as a labelled extra |
| "One-time transfer vs monthly rebalancing" | Monthly rebalancing of pension savings is unrealistic. If kept later, label it hypothetical and compare with the realistic case. |

### DROP or CHANGE
| Item | Decision |
|---|---|
| "What 1 mln ₸ became … **on a deposit**" | **Drop the deposit** (F1). Keep manager vs ENPF and the "needed to keep pace with prices" CPI line. |
| "Automatic update every month" | Change to a real, documented **"Update data" command** (`make update-data`) that downloads, saves raw files with pull date, and appends the forward ledger. A promised automatic update that doesn't run would be fake functionality. |
| "Reliable / could be luck" as a binary badge | Change to interval + plain sentence (see MUST). |

---

## 5. Updated page map and first screen

Sidebar order: **Overview · Compare managers · Risk · Portfolio composition · Forecast · Rule Lab · Data & Methodology**

**Overview, top to bottom (F2, F3, F4, F6):**
1. Three-step guided controls: manager · savings ₸ · window (default **Last 5Y**, ending at the latest month); "as of {month}" chip.
2. **The instructor's return-comparison chart** (F2), IPMs vs ENPF/NBK, no deposit.
3. **Main answer sentence** (M² differential, pp/yr, window) + its interval in plain words + "Trace this number".
4. **"Risk, in plain words"** card (F4): worst fall in ₸ with dates, recovery months, typical swing, real return.
5. Teasers linking to **Portfolio composition** (F7) and **Forecast** (F5): "What's inside?" and "What could this mean at retirement? (scenario)".
6. Honesty strip.

**Rule Lab (brief + F6):**
- add the **"Today" card** at the top: latest signal → position next month, data through {month}, frozen @ `freeze-w13`;
- benchmark = ENPF/NBK (no deposit);
- everything else as in GA2 §2 and E1–E8.

---

## 6. Data the team must provide or confirm (never invent)

| Need | For | Source to use | Status |
|---|---|---|---|
| Monthly returns of ENPF/NBK and each IPM | All | Official ENPF / IPM / ARDFM disclosures | confirm coverage |
| Portfolio structure by asset class (and currency) | F7 | Official ENPF / IPM disclosures | **new — collect** |
| CPI (monthly) | F4, F5 | Bureau of National Statistics | confirm |
| Pension contribution rate(s) and eligibility for transfer to IPMs | F5 | Official legal source (cite) | **new — confirm, do not assume** |
| Risk-free proxy (for Sharpe/M² and backtest cash) | E1, B2 | NBK base rate or short government securities, documented | confirm (not a deposit rate) |
| The instructor's chart | F2 | Team's notes / screenshot | **new — provide** |
| Meaning of F6 | F6 | Team's notes from the defence | **confirm interpretation** |

---

## 7. Definition of done for GA2 (all must be ✅)

**Instructor feedback**
- [ ] F1: no deposit comparison anywhere in the UI; recorded in `REUSE_CHANGES.md`/`DECISIONS.md`.
- [ ] F2: the confirmed return-comparison chart is the first thing on the Overview.
- [ ] F3: guided first screen, plain-language answer sentence, tooltips, "For specialists" section.
- [ ] F4: "Risk, in plain words" block with worst fall, recovery, swing, VaR, real return and interval reading (multiple comparisons adjusted).
- [ ] F5: Forecast page (Monte Carlo, contributions, percentiles, fan chart, assumptions, SCENARIO label) with tests.
- [ ] F6: trailing default windows ending at the latest month; "as of" on every page; Rule Lab "Today" card; forward ledger started after the freeze.
- [ ] F7: Portfolio composition from official sources, as-of dated, traceable, gaps shown.

**GA2 brief**
- [ ] Rule Card R1–R8 (team wrote R3–R5, R8), frozen at `freeze-w13`.
- [ ] Lagged position; cash earns rf; toy, canary, cost and drawdown tests pass in one command.
- [ ] E1–E8 script-generated, same window, Sharpe ± SE, intervals, costs + break-even, neighbours, start dates, test opened once, trial count + noise benchmark, VaR.
- [ ] `trials.csv` complete and append-only.
- [ ] `RESULT_CARD.md` written by the team; product numbers = evidence.
- [ ] Rule Lab in the GA1 product, one command, with trial counter, costs toggle and verdict.
- [ ] `REUSE_CHANGES.md` (incl. "Changed after feedback" F1–F7), `AI_USE.md` (specific), `DECISIONS.md`, `CONTRIBUTIONS.md`.

**Always**
- [ ] No maths in UI, no hard-coded numbers, offline works, no secrets, no fake buttons, no fabricated data, honest wording.
