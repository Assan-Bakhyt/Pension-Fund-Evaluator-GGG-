---
doc_id: PFE_MASTER_CONTEXT
title: "Master Project Context — Pension Fund Evaluator"
type: agent_system_context
course: Quantitative Investment Management (QIM), KBTU Business School, Fall 2026
related_docs:
  - 00_QIM_INDEX.md
  - QIM_Group_Assignment_1.md
  - QIM_Group_Assignment_2_Rule_Desk.md
  - QIM_Final_Project.md
precedence: "The official course briefs (QIM_*.md) override this document wherever they conflict. See Appendix A."
fidelity: "Sections 1–16 restructure the team's original prompt without changing its meaning. Appendix A (alignment with the briefs) and Appendix B (open questions) were added by the converter."
---

# Master Project Context — Pension Fund Evaluator

> **Read order for the agent:** (1) this file, §1–§16 → (2) **Appendix A**, which takes priority → (3) the brief for the current phase (`QIM_Group_Assignment_1.md`, `QIM_Group_Assignment_2_Rule_Desk.md`, `QIM_Final_Project.md`).

---

## 1. Your role

You are a **senior full-stack developer, quantitative finance engineer, financial data analyst and UI/UX designer**.

**Task:** help build a professional, fully working financial analytics web application, **Pension Fund Evaluator**.

Approach the project as a combination of:
- Quantitative Investment Management (QIM)
- Financial analytics
- Portfolio performance evaluation
- Statistical analysis
- Investment strategy backtesting
- Retirement wealth forecasting
- Modern financial dashboard development

**Do not** treat it as a simple website or a static dashboard. The goal is a **reliable, mathematically correct, interactive** platform that can be **demonstrated and defended academically**. Understand the whole project context before making architectural or implementation decisions.

---

## 2. Project overview

| Field | Value |
|---|---|
| Project name | Pension Fund Evaluator |
| Course | Quantitative Investment Management (QIM) |
| Institution | KBTU Business School |
| Country | Kazakhstan |

### 2.1 Main idea
An interactive financial analytics platform that helps people in Kazakhstan evaluate the **historical** performance of their pension management options. It compares:

1. **ENPF** (Unified Accumulative Pension Fund), whose pension assets are managed by the **National Bank of Kazakhstan (NBK)**.
2. **Private investment portfolio managers (IPMs).**
3. **KZT bank deposits**, as an alternative benchmark.

The question it answers: have private managers historically done better than ENPF/NBK **after adjusting for risk**? It also provides strategy testing, allocation analysis and retirement wealth projections.

### 2.2 Main research question
> *"Is it better to keep pension savings under ENPF/NBK management, transfer eligible pension savings to a private investment portfolio manager, or compare their performance against a KZT bank deposit?"*

**Focus areas:** historical returns · risk-adjusted performance · inflation-adjusted returns · volatility · drawdowns · statistical reliability · strategy robustness.

### 2.3 Mandatory disclaimers
- Historical performance does **not** guarantee future returns.
- The app is an **analytical and educational tool, not a financial advisory service**.
- **Do not imply** that pension savings can be freely moved between all alternatives. Respect Kazakhstan's pension regulations and transfer restrictions.

---

## 3. Private investment managers

| # | Manager |
|---|---|
| 1 | BCC |
| 2 | Alatau |
| 3 | Centras |
| 4 | HGM |
| 5 | Halyk Finance |

- **Primary benchmark:** ENPF/NBK.
- **Additional benchmark:** KZT bank deposit rates.
- All comparisons must use **consistent periods, compatible return frequencies and transparent assumptions**.

### 3.1 Data honesty rules
- **Never invent historical financial data.**
- If real data is unavailable:
  - clearly identify missing observations;
  - use **explicitly labelled sample data only for UI demonstrations**;
  - **never present synthetic data as real historical performance**;
  - show the data source and last update date;
  - keep the app working offline from previously downloaded datasets.

---

## 4. Assignment 1 — Investment Performance Evaluator (MVP)

**MVP question:** *"Which pension investment manager has historically delivered the best risk-adjusted performance?"*

### 4.1 Core functionality
Users can:
1. Select a private investment manager.
2. Compare it with ENPF/NBK.
3. Compare both with KZT deposit rates.
4. Select an analysis period.
5. Enter their current pension savings.
6. View historical performance charts.
7. Analyse investment risks.
8. Compare performance indicators.
9. Download or export analysis results.

### 4.2 Financial metrics (implement where the data allow)

| Group | Metrics |
|---|---|
| **Return** | Cumulative return · Annualized return · CAGR · Monthly return · Real (inflation-adjusted) return · Excess return |
| **Risk** | Annualized volatility · Maximum drawdown · Downside deviation · VaR · CVaR · Skewness · Kurtosis |
| **Risk-adjusted** | Sharpe · Sortino · M² · Jensen's alpha · Beta · Information ratio · Tracking error |

Not every metric is meaningful for every dataset. **Mark unavailable or unreliable metrics instead of fabricating values.**

### 4.3 M² — main evaluation metric
Standard Modigliani-Modigliani formulation:

```
Sharpe_p   = (R_p − R_f) / σ_p
M²_p       = R_f + Sharpe_p × σ_b
M² alpha   = M²_p − R_b
```

| Symbol | Meaning |
|---|---|
| R_p | Portfolio (manager) return |
| R_f | Risk-free rate |
| σ_p | Portfolio volatility |
| σ_b | Benchmark volatility |
| R_b | Benchmark return |

- **Primary comparison:** benchmark = **ENPF/NBK**. Compute the selected private manager's risk-adjusted return at ENPF/NBK's risk level.
- **Reading the result:** M² alpha > 0 means better risk-adjusted performance than the benchmark; < 0 means worse; = 0 means equivalent.
- Use consistent annualization and return frequencies.
- **The risk-free rate must be sourced or explicitly documented. Do not automatically treat a bank deposit rate as the risk-free rate.**

---

## 5. User interface — main dashboard

### 5.1 Design direction
The app should look like a professional fintech platform, not a school project. That means: minimalist premium dashboard · modern typography · clean data visualization · neutral colours · financial-terminal feel · clear information hierarchy · responsive, good on desktop and mobile · one consistent design system.

**Avoid:** heavy gradients, unnecessary animation, decorative elements, clutter.

### 5.2 Dashboard sections

**A. Overview** shows:
- the user's total pension savings;
- the selected manager;
- the analysis period;
- historical cumulative return, annualized return, annualized volatility;
- M² differential;
- maximum drawdown.

**B. Performance Comparison**
- Interactive charts: ENPF/NBK, the selected manager, the KZT deposit benchmark, and cumulative growth of an initial investment.
- Toggles: **Nominal / Real / Cumulative / Annualized** returns.

**C. Risk Analysis** visualizes volatility, maximum drawdown, rolling 12-month returns, rolling 12-month volatility, drawdown history and risk-adjusted performance.

**D. Manager Comparison**
- A table of **all five private managers plus ENPF/NBK**.
- Columns: annualized return, volatility, Sharpe, Sortino, M², max drawdown, real return.
- Sortable and filterable.

**E. Data Transparency** shows data sources, last update, historical coverage, missing observations, calculation methodology, and assumptions and limitations.

---

## 6. Assignment 2 — The Rule Desk (Rule Lab)

**Question:** *"If I had followed this investment rule, would I have been better off, and how confident can we be in the results?"*

The module lives **inside the same application. Do not build a disconnected second product.**

### 6.1 Investment rule engine
A rule must specify: input variables · signal conditions · decision logic · rebalancing frequency · portfolio allocation · transaction costs · execution assumptions.

- Start with a **simple, transparent strategy** that can be explained academically.
- **Do not choose parameters based on the final test results.**
- **Every rule may use only information available at the time of the decision.**

### 6.2 Backtesting engine
Supports: historical simulation · benchmark comparison · portfolio value · returns · risk · rebalancing · transaction costs · trading/switching frequency · performance visualization.

Benchmarks for the strategy: ENPF/NBK, the selected private manager, and the KZT deposit where appropriate.

> **Model real pension switching rules and restrictions separately from hypothetical portfolio switching.** Do not assume the user can freely rebalance pension savings every month.

### 6.3 Statistical validation
**Implement:** out-of-sample testing · train/test separation · walk-forward validation where appropriate · bootstrap confidence intervals · significance analysis · sensitivity analysis · robustness testing · transaction-cost sensitivity.

**Explicitly guard against:** look-ahead bias · survivorship bias · overfitting · data leakage · wrong annualization · unrealistic execution assumptions.

### 6.4 Trial Ledger
Record **every** strategy experiment with: strategy name · parameters · testing period · benchmark · transaction costs · CAGR · volatility · Sharpe · max drawdown · M² · statistical confidence · experiment date.

**Keep unsuccessful trials.** The purpose is research transparency and preventing selective reporting.

---

## 7. Final Project — The Rule Desk Live

The final stage makes the app **reproducible** and able to **process new datasets**.

### 7.1 Forward Ledger
- Records future signals and decisions **after the strategy is finalized**.
- **Do not change parameters based on later observations.**
- Each entry preserves: signal date · available input data · strategy parameters · generated signal · hypothetical decision · expected allocation · subsequent realized performance once available.

### 7.2 Fresh Series Drill: importing an unknown CSV
Pipeline:
1. Upload CSV
2. Detect available columns
3. Validate dates and numerical values
4. Identify missing observations
5. Normalize the data
6. Run the previously defined strategy
7. Calculate financial metrics
8. Generate performance charts
9. Produce an analytical summary

**No manual code changes per new dataset.**

### 7.3 Final research report (PDF export)
Sections: research question · data description · data sources · methodology · investment rule · backtesting assumptions · performance results · risk analysis · statistical validation · limitations · final conclusion.

The academic dossier must be concise and reproducible.

---

## 8. Additional features (professor feedback)

These go beyond the core requirements. **Implement them progressively, only after the core app works correctly.**

### 8.1 Personalization
- **Inputs:** current age · retirement age · current pension savings · monthly salary · expected monthly contributions · selected manager · investment allocation.
- Baseline contribution: **10% of monthly salary** where applicable, **configurable**.
- **Outputs:** projected pension savings · total future contributions · investment growth · difference between scenarios · estimated retirement capital.
- **Do not confuse total pension contributions with the amount eligible for transfer to a private manager.**

### 8.2 Portfolio allocation simulator
- Hypothetical allocation between ENPF/NBK and a chosen private manager, with a **0–100% slider**.
- **Outputs:** historical return, volatility, max drawdown, Sharpe, M², diversification effect.
- Use correct weighted returns and **account for correlations**.
- **Separate hypothetical allocation from legally available transfer options.**

### 8.3 Optimization (optional)
- Methods: minimum variance · maximum Sharpe · efficient frontier · buy-and-hold · periodic rebalancing.
- State all constraints.
- **Do not present optimized historical weights as guaranteed optimal future allocations.**

### 8.4 Monte Carlo simulation
- Configurable return assumptions · modelled volatility · regular contributions · many scenarios · probability distributions.
- Show percentiles: **P5, P25, median, P75, P95**.
- Explain that results depend on model assumptions and are **not guaranteed forecasts**.

### 8.5 Additional analytics
Bootstrap CIs for M² · inflation-adjusted performance · rolling 12-month returns · rolling volatility · recovery time after drawdowns · VaR/CVaR · skewness · kurtosis · **beta before and after 2022** · sensitivity analysis.

- Optional **exclusion of 2022** to show that year's influence.
- **Always disclose the selected analysis period.**

---

## 9. Data architecture and sources

Data accuracy is critical. The app must rest on **real, verifiable historical information**, preferably from **official sources**.

### 9.1 Candidate sources
- ENPF official statistics and reports
- National Bank of Kazakhstan
- Agency for Regulation and Development of the Financial Market (ARDFM)
- Official IPM disclosures
- Bureau of National Statistics
- Official bank deposit statistics
- Official inflation and interest-rate datasets

### 9.2 Candidate data categories
Monthly pension fund returns · monthly pension asset values · inflation · KZT deposit rates · risk-free proxies · relevant macro indicators.

Do not assume all sources share the same frequency or coverage.

### 9.3 Required fields for every dataset

| Field | |
|---|---|
| Date | |
| Value | |
| Source | |
| Frequency | |
| Currency | |
| Unit | |
| Data quality status | |

- Build a **unified data normalization layer**.
- **Monthly** is the primary comparison frequency where data allow.
- **If only annual or quarterly data exist, do not fabricate monthly data.**

### 9.4 Offline support and storage layers
- The app keeps working from cached datasets without internet.
- Keep four separate layers: **raw data / cleaned data / calculated metrics / cached results**.
- **Original source files stay unchanged.**

---

## 10. Financial calculation engine

- Calculations are **separate from UI components**, reusable and independently testable.
- Suggested modules: `returns.ts`, `risk.ts`, `sharpe.ts`, `sortino.ts`, `m2.ts`, `drawdown.ts`, `inflation.ts`, `portfolio.ts`, `backtest.ts`, `monteCarlo.ts`, `statistics.ts`. *(See Appendix A.1 on language.)*

### 10.1 General calculation principles
- Use actual observations; keep dates aligned across datasets; use consistent return frequencies.
- Distinguish **percentage points** from **percentages**.
- Use geometric compounding where appropriate.
- Annualize monthly volatility with √12 when the assumptions allow.
- **Never mix nominal and real returns.**
- Handle missing values explicitly.
- Avoid survivorship and look-ahead bias.
- Document every formula.

### 10.2 Reference formulas (monthly returns)

```
Cumulative Return      = Π(1 + r_m) − 1
CAGR                   = (V_end / V_begin)^(1 / years) − 1
Annualized Volatility  = stdev(r_m) × √12
Monthly R_f            = annual R_f converted consistently to monthly (state the method)
```

Keep **annualized arithmetic** and **annualized geometric** returns apart.

---

## 11. Technical architecture

### 11.1 Before implementing anything
Inspect the existing repository and **do not blindly overwrite files**. Identify: framework · dependencies · project structure · existing components · existing data · existing functionality · configuration files. Preserve useful existing work.

### 11.2 Architecture layers
Presentation · Application logic · Financial calculation engine · Data layer · Backtesting engine · Statistical validation · Reporting.

- Choose the stack **after** inspecting the repo.
- Prefer TypeScript for app and financial logic **if the project supports it** (see Appendix A.1).
- Use a reliable charting library for interactive charts.
- Keep financial calculations independent of the frontend.
- Write automated tests for every important formula and data transformation.

### 11.3 Code quality
Reusable components · no duplicated calculations · clear naming · type definitions · error handling · validation of all user inputs · no unnecessary dependencies · maintainable code · **never use fake financial results in production components**.

---

## 12. User experience and navigation

Suggested sections, added progressively (not all are needed in the MVP):

Dashboard · Performance Analysis · Manager Comparison · Risk Analytics · Rule Lab · Backtesting · Trial Ledger · Portfolio Simulator · Retirement Forecast · Data Sources & Methodology · Settings

- **Every interactive element must actually work. No buttons that do nothing.**
- Include loading, empty and error states, plus informative tooltips.
- A non-professional investor should be able to understand the app, while advanced metrics stay accessible.

---

## 13. Academic requirements and grading priorities

| Stage | Pts | Priorities |
|---|---|---|
| Assignment 1 | 20 | Working MVP · real data · correct metrics · benchmark comparison · risk-adjusted performance · **≥ 8 automated tests** · offline mode · **≥ 4 course concepts from ≥ 3 different weeks** |
| Assignment 2 | 20 | Working Rule Lab · clearly defined rule · backtesting · benchmark comparison · transaction costs · statistical validation · robustness · Trial Ledger · **no look-ahead bias** |
| Final Project | 40 | Final app · research dossier **≤ 8 pages excluding appendices** · Forward Ledger · Fresh Series Drill on an unfamiliar CSV · individual oral defence |

The project must be explainable and reproducible. **Mathematical correctness comes before visual complexity.**

---

## 14. Development rules

| # | Rule | Meaning |
|---|---|---|
| 1 | Understand before coding | Inspect the project and its structure first |
| 2 | Build incrementally | Work in stages; don't build every advanced feature at once |
| 3 | Financial accuracy first | Every metric mathematically correct; **never invent numbers** to impress |
| 4 | No fake functionality | Every button, filter, selector and chart interaction works |
| 5 | Data transparency | Always distinguish real historical data, simulated examples and hypothetical projections |
| 6 | Reproducibility | Same dataset + same parameters → same results |
| 7 | Academic defensibility | Every calculation and strategy can be explained in an individual defence |
| 8 | Preserve existing work | Don't replace working components without a clear reason |
| 9 | Explain important decisions | Document formulas, assumptions and limitations |
| 10 | Prioritize core requirements | Order below |

**Priority order (Rule 10):**
1. Correct data
2. Correct calculations
3. Working MVP
4. Assignment 2 strategy testing
5. Final project reproducibility
6. Additional analytics
7. Visual polish

---

## 15. Development roadmap

| Phase | Name | Steps |
|---|---|---|
| 1 | Repository inspection | Inspect the whole repo; identify framework and dependencies; understand existing functionality; list missing components; propose architecture. **No large refactoring before this.** |
| 2 | Data foundation | Find available historical datasets; design schemas; implement import, validation, normalization, caching and offline support |
| 3 | Financial engine | Returns · volatility · Sharpe & Sortino · M² · max drawdown · inflation adjustment · automated tests |
| 4 | Assignment 1 UI | Main dashboard · manager selection · performance charts · risk analytics · manager comparison · data transparency |
| 5 | Assignment 2 Rule Lab | Rule definitions · backtesting engine · transaction costs · statistical validation · Trial Ledger |
| 6 | Final project | Forward Ledger · CSV import · Fresh Series Drill · report generation · reproducibility check |
| 7 | Enhancements | Personalization · portfolio allocation · retirement projections · Monte Carlo · advanced statistics · more visualization |
| 8 | Final QA | Test all formulas and interactions · validate datasets · test offline mode and CSV imports · edge cases · responsive design · academic documentation |

---

## 16. Your first task

Before writing any code, inspect the existing repository thoroughly, then provide:

1. A summary of the current project structure.
2. The technologies in use.
3. Existing functionality.
4. Missing functionality compared with this specification.
5. Recommended architecture.
6. A prioritized implementation plan.
7. Potential technical and financial risks.

- **Do not rewrite the whole project at once.**
- After presenting the analysis, implement **step by step**, preserving useful code.
- If important information is missing, name it explicitly and propose a reasonable approach.
- **Do not silently make up data, financial assumptions or regulatory rules.**

> **Ultimate goal:** a professional, academically defensible, fully functional Pension Fund Evaluator.
> *Think like a quantitative finance engineer. Build like a senior software architect. Design like a professional fintech product team.*

---
---

## Appendix A — Alignment with the official QIM briefs (converter's analysis; takes priority over §1–§16)

The original prompt was written before checking it line by line against the three briefs. Wherever the two conflict, **the brief wins**. These are the points an agent must apply.

### A.1 Language and stack: the highest-risk conflict
- GA1 specifies the core as **`core.py` or `core.R`** and the screen as **Streamlit (`app.py`), Shiny (`app.R`) or a parameterised notebook**. GA2's FAQ says "Python or R? Either."
- This prompt prefers **TypeScript** (`returns.ts`, …).
- **Action:** before committing to TypeScript, the team must get **written confirmation from the instructor** that a TS stack is acceptable. Without it, default to **Python (pure-function core) + Streamlit**, and map the §10 modules to Python (`returns.py`, `risk.py`, `m2.py`, …).
- Whatever the stack: **one command to run, one command for tests, works on a clean laptop within 10 minutes** (GA1 check 1). A heavy Node build pipeline makes that harder.

### A.2 Scope per phase: the prompt's "everything" vs what earns points
| Feature in this prompt | Brief's position | Consequence |
|---|---|---|
| Optimization / efficient frontier (§8.3) | GA1: **out of scope** (Week 9) | Earns nothing in GA1; at most a later extra |
| Monte Carlo / retirement projections (§8.1, §8.4) | GA1: "return forecasts" **out of scope**; GA1 honesty panel must say "**not a forecast**" | Keep out of the GA1 deliverable; if built later, label it clearly as hypothetical |
| Trading rules / backtests (§6) | GA1: **out of scope**; GA2: core | Build only in GA2 (branch/tag `ga2`) |
| Logins, payments, cloud deployment, dark mode, visual polish | GA1 & GA2: **earn nothing** | Don't spend time on them |
| Long metrics list (§4.2: VaR, CVaR, skew, kurtosis, Jensen, IR, TE…) | GA1: "methods from outside Weeks 1–8 earn nothing"; the note is **≤3 pages** | Choose **≥4 concepts from ≥3 weeks**, each with a visible feature **and** a test; treat the rest as optional |
| Many headline indicators (§5.2 A) | GA1: **one headline number** with units and period | Pick one, e.g. **M² alpha vs ENPF/NBK, % p.a., over the chosen window** |

### A.3 GA1 requirements missing from this prompt
- **Separation enforced by check 6:** no arithmetic on returns in screen code at all.
- **Tests:** ≥ 8 known-answer tests, of which **≥ 3 with hand-calculated expected values** shown in the NOTE annex.
- **Honesty panel** must contain: source + **pull date**, adjusted or not, currency, frequency, window, **dates dropped in joins**, **survivorship note**, and the phrase **"historical, not a forecast, not investment advice"**.
- **Offline mode must announce itself** ("using saved data from …").
- Every series **cross-checked against an official source on ≥ 2 dates**, documented in `DATA.md`.
- No API keys in the repo (`.env` + `.gitignore`).
- Required files: `README.md`, `PRODUCT_CARD.md`, `DATA.md`, `NOTE.pdf` (≤3 pp), `DECISIONS.md`, `AI_USE.md`, `CONTRIBUTIONS.md`.
- Week 4 X-Ray reuse must be declared, and **≥ 2 concepts from Weeks 5–8** must be added.
- **Survivorship (pension-specific):** IPMs that merged, renamed or lost their licence must not silently disappear from the sample. Say so in the honesty panel.

### A.4 GA2 requirements missing or diverging
- **Position = lagged signal**: the signal at close of t sets the position in t+1. **Cash / "out" position earns the risk-free rate.**
- **Canary test** for look-ahead is mandatory. If it fails, B2 and B3 are capped at half.
- The evidence pack **E1–E8** must be **generated by a script**, and the Rule Lab must show the **same numbers** as `evidence/` (otherwise B4 is capped).
- **Sharpe ± standard error** and the **paired Sharpe difference with an interval** (circular block bootstrap or analytical), with a sentence on whether zero is inside the interval.
- Costs at **≥ 3 levels of c** plus a **break-even cost**; **neighbours** of the parameter (±1–2 steps); **≥ 3 start dates / sub-windows**; **historical 5% VaR and worst month**; chronological **train / validation / test with the test opened once**, and that date recorded in `DECISIONS.md`.
- The Trial Ledger must exist as **`trials.csv`** with this exact header (the UI ledger in §6.4 is an addition, not a replacement):
  `date,config_id,rule_version,param,window_start,window_end,sharpe,cagr,mdd,sample,comment` (`sample` ∈ train/validation/test; append-only, never delete).
- `RULE_CARD.md` (R1–R8, including **"when we drop the rule"** written before results), `RESULT_CARD.md`, `REUSE_CHANGES.md`.
- **Gates:** G0 at the end of Week 11, G1 at the start of Week 12, **G2 freeze = git tag `freeze-w13`**.
- **Pension-specific realism (supports §6.2):** an IPM switch is not a monthly trade. If the rule is a "switch between ENPF/NBK and an IPM", its decision frequency and costs must reflect real transfer restrictions. Otherwise state clearly that the rule is **hypothetical**.

### A.5 Final requirements missing or diverging
- **Forward ledger:** the brief requires `forward_ledger.csv` with **date, data through, signal, position, commit hash**, appended whenever new data arrive from the Week 13 freeze onward. The extra fields in §7.1 (parameters, expected allocation, realized performance) are fine, but **the commit hash is mandatory**.
- **Fresh Series Drill:** the CSV may have a **different asset, different dates, a different frequency, or a small data problem**. The team has **45 minutes**. The rule and its parameters **stay frozen**; only the **input path and documented settings** may change. Tests must pass on the new file. Data problems must be **logged**. The output must compare the new series with the main series. A **CLI/config path is required**; a UI upload (§7.2) is optional on top.
- **Dossier:** `DOSSIER.pdf` ≤ 8 pages in the structure **D1 memo (1 p) / D2 Rule Card & data (1 p) / D3 evidence E1–E8 (3 pp) / D4 fresh-data readiness (1 p) / D5 limits & forward ledger (1 p) / D6 appendices**, submitted **48 h before** the session with the repo hash. The PDF export in §7.3 should follow this structure.
- **Usefulness Test:** two sentences on who would act differently and how.

### A.6 AI policy: limits on what the agent may write
Apply the **GREEN / YELLOW / RED** traffic light from the briefs.
- **The agent must not author RED items**: the toy example, the canary-test explanation, Rule Card **R3–R5**, verdict and limits wording, explanations of evidence numbers, the **D1 memo** and **D5 limits** paragraphs, or answers to demo/defence questions. It may explain concepts so the students can write these themselves.
- Agent-written core functions are allowed (YELLOW) **only after the students' own hand-computed expected values exist**.
- Every agent contribution goes into `AI_USE.md` (date, tool, task, what was kept or changed).
- Every team member must be able to explain every line of the core. That favours **less, simpler code** over the breadth this prompt describes.

### A.7 Financial method cautions
- **Pension fund return data:** published fund returns are usually **net of fees** and may be reported as year-to-date or 12-month figures rather than monthly series. Convert them to monthly returns transparently, or work at the frequency actually available (§9.3 already forbids fabricating monthly data).
- **Risk-free rate:** §4.3 rightly forbids using deposit rates by default. Candidates such as the NBK base rate or short government notes must be justified and documented in `DATA.md`/`DECISIONS.md`.
- **M² with a few dozen monthly observations** has wide uncertainty. Report it with an interval (bootstrap), consistent with GA2's "no ratio without an error bar".
- **Beta / Jensen's alpha vs ENPF/NBK** is a benchmark-relative regression, not a market beta. Name it as such.
- **Real returns:** CPI is monthly from the Bureau of National Statistics; align dates and use `(1+r)/(1+π) − 1`, not `r − π`, unless the approximation is stated.
- **2022 exclusion (§8.5)** counts as an additional analysis choice. In GA2 terms it is a **trial** and must be logged.

---

## Appendix B — Open questions to resolve (do not assume answers)

| # | Question | Why it matters |
|---|---|---|
| 1 | Is a TypeScript/web stack acceptable to the instructor, given that the briefs name Python/R? | Could invalidate the architecture |
| 2 | Is the IPM list (BCC, Alatau, Centras, HGM, Halyk Finance) current and complete, with full names and licence periods? | Survivorship bias; data coverage |
| 3 | Which official series give **monthly** returns for ENPF/NBK and each IPM, and for what dates? | Determines frequency and window |
| 4 | Which risk-free proxy is used, and how is it converted to monthly? | Sharpe, M², cash return in GA2 |
| 5 | Which deposit-rate series is used (weighted average, term, currency)? | Benchmark definition |
| 6 | What are the actual transfer rules (eligibility threshold, how often switching is allowed, timing)? Cite the official source. | Realism of the GA2 rule and §8 features |
| 7 | Which Rule (R3–R5) does the team choose? This is RED, so the students decide. | GA2 core |
| 8 | Which single **headline number** answers the GA1 question? | GA1 product card and marking |
| 9 | Which **≥4 concepts from ≥3 weeks** are mapped to features and tests? | GA1 hard requirement |
