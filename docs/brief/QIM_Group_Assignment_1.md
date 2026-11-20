---
doc_id: QIM_GA1
title: "Group Assignment 1 — Ship an Investment MVP"
course: Quantitative Investment Management (QIM), KBTU Business School, Fall 2026
term: Term 1
points: 20
source_file: QIM_Group_Assignment_1.pdf (5 pages)
part_of: "One project thread: GA1 (product) → GA2 (rule + evidence) → Final (live defence)"
related_docs: [QIM_GA2_Rule_Desk, QIM_Final_Project]
fidelity: "Sections 1–6 and Appendices A–B are a faithful restructuring of the source. Section 'Agent notes' is analysis added by the converter, NOT part of the brief."
---

# Group Assignment 1 — Ship an Investment MVP

> **Goal (one sentence):** Build a small, working investment app that answers **one real question for one real user**, using material from **Weeks 1–8**, and **prove that its numbers are right**.

## 0. Key facts

| Field | Value |
|---|---|
| Assessment | Group Assignment 1, Term 1, **20 points** |
| Team | Up to **3 students**, registered with the instructor |
| Theory allowed | **Weeks 1–8 only**: market data, returns, risk and diversification, Sharpe ratio, beta, portfolio weights and rebalancing |
| AI use (syllabus §9) | Implementation = **GREEN**; analysis & interpretation = **YELLOW**; demo questions = **RED** |
| Released | Week 4 |
| Milestone 1 | Week 5 — team + product card + data contract |
| Milestone 2 | Week 7 — working core with tests (10-minute check-in) |
| Final submission + demo | After the Week 8 class; date announced on Teams, within the Term 1 attestation |
| Late policy (syllabus §7) | ×0.7 if up to 12 h late; ×0.5 if up to 24 h; then **0** |

---

## 1. The task

- Pick **one track** (or propose your own), write a **product card**, and ship an **MVP that runs on the examiner's laptop**, plus a **short analysis note** and a **5-minute demo**.
- Each track is a question real investors ask.
- Tracks are **first come, first served**: **max 2 teams per track**, each with a different **twist** (assets, market or user).
- **Hard requirement:** the app must use **≥ 4 concepts from ≥ 3 different weeks** of Weeks 1–8. **Each concept must be (a) visible as a feature and (b) covered by a test.**

### 1.1 Tracks

| # | Track | User's question | Weeks | Real-life hook |
|---|---|---|---|---|
| 1 | Time Machine Pro | "Which mix of dollars, gold, S&P 500 and a tenge deposit protected my purchasing power best since date D, and at what risk?" | 2, 3, 4, 5, 8 | Tenge float, 20 Aug 2015: 188 → 255 ₸ per dollar in one day |
| 2 | Concentration alarm | "How much riskier is holding one stock, for example my employer's, than a diversified portfolio?" | 3, 4, 6, 8 | Enron: 62% of employees' 401(k) assets in Enron stock at end-2000 |
| 3 | Rebalancing simulator | "Does rebalancing monthly beat buy-and-hold, and what do trading costs do to it?" | 3, 4, 5, 8 | Every robo-advisor sells rebalancing as a feature |
| 4 | Market exposure explorer | "How much of this stock's movement is just the market?" | 2, 3, 6 | Kaspi on 19 Sep 2024 (short report) vs a market day |
| 5 | Crypto sleeve | "What does 0–10% Bitcoin do to a 60/40 portfolio's return, volatility and worst fall?" | 3, 4, 5, 8 | Bitcoin: −76.6% from Nov 2021 to Nov 2022 |
| 6 | Fund claim fact-checker | "Is this fund's advertised performance real once I compare it with a benchmark and adjust for risk?" | 2, 3, 5, 6 | Marketing shows total return; you show Sharpe and beta |
| 7 | Household savings shield | "Where should a family in Almaty keep a 3-month emergency fund: tenge deposit, dollars or gold?" | 2, 3, 4, 5 | Gold +63.7% in 2025 (GLD); tenge 2014 and 2015 devaluations |
| 8 | Your own idea | Proposed in Milestone 1 | any 3 | Must be approved by the instructor **in writing** |

### 1.2 Out of scope (earns nothing here)

- Portfolio optimisation and the efficient frontier (Week 9)
- Trading signals and backtests of trading rules (Weeks 10–12)
- Return forecasts
- Machine learning
- Logins, payments, cloud deployment

---

## 2. What the MVP must do

The MVP:
- runs **locally with one command**;
- answers its question with **one headline number**;
- keeps the **maths separate from the screen**, so it can be tested;
- does **not** need to be beautiful.

### 2.1 Architecture — three layers + tests (as in the Week 4 lecture)

| Layer | File(s) | Rule |
|---|---|---|
| **Data** | `data.py`, `data/raw/` | Downloads from an API or public source; saves each raw file **with source and pull date**; **falls back to the saved file when offline**. Raw files are **never edited by hand**. |
| **Core** | `core.py` or `core.R` | **Pure functions for every formula.** No internet, no UI. |
| **Tests** | `tests/` | **≥ 8 known-answer tests**, of which **≥ 3** have expected values **calculated by hand** (shown in the note's annex). |
| **Screen** | `app.py` (Streamlit), `app.R` (Shiny), or a parameterised notebook | **Calls core functions only. No calculations in screen code.** |

### 2.2 Minimum features

1. **User-changeable inputs** (dates, assets, weights, amount or cost) with sensible defaults.
2. A **headline number** answering the product card's question, **with units and period**.
3. **At least one chart** supporting the headline.
4. A **comparison against a simple benchmark** (100% index, equal weights, or a tenge deposit).
5. An **honesty panel** containing: source and pull date; adjusted or not; currency; frequency; window; dates dropped in joins; survivorship note; and the statement **"historical, not a forecast, not investment advice"**.
6. **Offline behaviour:** with the network off, the app loads saved data **and says so**.

### 2.3 Data and API rules

- Any **free public source** is allowed (Appendix B). Paid APIs, Bloomberg and cloud hosting are **not required**.
- **Never commit API keys.** Keep them in `.env` (listed in `.gitignore`); explain in the README how to add one.
- Use **adjusted prices** for returns and **state the currency of every series**. When mixing tenge and dollar series, **show the conversion**.
- **Cross-check every series against an official source on ≥ 2 dates.**
  - Example given: Yahoo's USD/KZT history **before February 2014** shows ≈ **183 ₸**, while the official rate was ≈ **155 ₸**.
- **Synthetic data** allowed **only in tests**, and must be **labelled as synthetic**.

---

## 3. Starting point — the Week 4 "Portfolio Risk X-Ray"

- Starter files: `risk_core.py`, `test_risk_core.py`, `data.py`, `app.py`, `PROMPTS.md` — may be reused (syllabus §6.5).
- X-Ray already covers: volatility, drawdown, correlation, diversification benefit, concentration → **reusing it earns no marks on its own**.
- Your product **must**:
  - add **≥ 2 concepts from Weeks 5–8** (e.g. Sharpe vs a risk-free rate, beta vs an index, portfolio weights and rebalancing, buy-and-hold vs equal weight), **and**
  - answer a **different user question** than X-Ray.
- State **exactly what is reused and what is new** in both `README.md` and `AI_USE.md`.

---

## 4. Milestones and deliverables

| When | Milestone | Hand in | Feedback |
|---|---|---|---|
| Week 5 | 1. Team and product card | Members, track and twist; `PRODUCT_CARD.md` (Appendix A); data contract | Approved or returned within 48 h |
| Week 7 | 2. Working core | Core + tests running; **one hand-calculated test shown live** | Verbal; **not graded** |
| After Week 8 | Final submission + demo | Everything in 4.1; 5-min demo + 5 min individual questions | **Graded /20** |

### 4.1 Final submission — one zip **or** a Git repository link

| File | Content |
|---|---|
| `README.md` | What the app does in **two sentences**; install and run in **one command**; how to run the tests |
| `PRODUCT_CARD.md` | Final product card (Appendix A) |
| `DATA.md` | Every series: source, ticker/code, currency, frequency, adjusted or not, pull date, official cross-check, limitations |
| core, tests, app, `data/raw` | The product (§2) |
| `NOTE.pdf` | Analysis note, **max 3 pages**: (1) question and user; (2) data; (3) method — which course formulas and why; (4) results with numbers and one chart; (5) limits and what would change the answer. **Annex (unlimited):** hand calculations, test list, screenshots |
| `DECISIONS.md` | Syllabus §9.2 decision record: each major choice, alternatives, evidence, AI advice accepted or rejected |
| `AI_USE.md` | Syllabus §9.3 format: tool, location in code, prompts, what you changed, how you verified |
| `CONTRIBUTIONS.md` | Syllabus §9.4 format, **signed by every member** |

### 4.2 The demo (10 minutes per team)

- **5 minutes live:** the question → the headline number → **one changed input** → **one hand-checked number**.
- **5 minutes of questions to individual members** — **RED: no AI**.
- Expect questions like *"where in the code is this calculated?"* or *"change this formula now"* (syllabus §9.6).

---

## 5. Acceptance test — the examiner's eight checks (run them on yourself first)

1. Follow the README on a **clean laptop**: the app runs **within 10 minutes**.
2. Run the tests: **all pass**, and **≥ 8 exist**.
3. Pick one number on screen and **recompute it from `data/raw` in a spreadsheet**: it matches.
4. **Change one input**: the headline number **and** the chart update.
5. **Turn the network off and restart**: the app runs from saved data **and says so**.
6. **Search the screen code for arithmetic on returns**: none.
7. **Search the repository for keys or passwords**: none.
8. **Read the honesty panel**: source, pull date, currency, window and "not a forecast" are all present.

---

## 6. Marking (20 points)

Syllabus fixes no per-criterion weights; §6.2 lets the brief set emphasis. This is it:

| Criterion (syllabus §6.2) | What earns the points | Pts |
|---|---|---|
| Understanding and relevance | Clear product card; question matters to the user; course concepts correctly chosen | 2 |
| Data and sources | `DATA.md` complete; adjusted prices; currency handled; data problems found and stated | 3 |
| Choice and application of methods | Formulas from Weeks 1–8 correctly implemented in the core | 4 |
| Checking and critical interpretation | Known-answer tests incl. hand calculations; **checks 2–3 pass**; honest limits in the note | 4 |
| Practical usefulness | **Checks 1, 4, 5 pass**; the headline number answers the question | 3 |
| Communication and reproducibility | Note within 3 pages and readable; README works; demo within time | 2 |
| Responsible AI use, contribution, individual understanding | `AI_USE.md`, `DECISIONS.md`, `CONTRIBUTIONS.md` complete; each member answers their questions | 2 |
| **Total** | | **20** |

### 6.1 Caps and deductions

| Condition | Consequence |
|---|---|
| App does not run from the README | Practical usefulness = **0**; the rest marked from code and note |
| No tests, or tests don't match the core | Checking capped at **1 / 4** |
| Calculations inside screen code | Methods capped at **half** |
| Note over 3 pages | Excess **not read** |
| Individual performance | Individual marks **may differ within a team** (demo questions + contribution evidence, §6.2) |
| Fabricated data/tests/results, undisclosed AI use, API key in a public repo | Syllabus §9.5 + KBTU Academic Honesty Policy |

**Earns nothing extra:** visual polish, animations, logins, dark mode, more charts, methods from outside Weeks 1–8.
**Does earn credit:** an honest discussion of a result that did not work out.

---

## Appendix A — Product card template (Milestone 1, one page)

```markdown
# Product card - [app name]
Team: [names, student IDs]      Track: [#] + twist: [...]
User: [who, concretely - e.g. "a KBTU student with 500,000 KZT in savings"]
Question: [one sentence]
Decision it supports: [what the user will do differently]
Headline number: [name, units, period]
Benchmark: [what the number is compared with]

Course concepts used (at least 4, from at least 3 weeks):
| Concept | Week | Feature on screen | Test with known answer |

Data contract:
| Series | Source / ticker | Currency | Frequency | Adjusted? | Official cross-check |

One hand calculation we will reproduce in a test: [...]
```

## Appendix B — Free data sources and APIs

Check each provider's current terms and limits before relying on it; free tiers change.

| Source | What it gives | Access | Watch out |
|---|---|---|---|
| Yahoo Finance via `yfinance` / `quantmod` | Stocks, ETFs, indices, FX (`KZT=X`), crypto (`BTC-USD`); Kaspi (`KSPI`), Kazatomprom (`KAP.IL`), Halyk (`HSBK.IL`) | No key | Unofficial, rate-limited: **save the raw CSV** |
| Stooq | Daily CSV downloads for many markets | No key | Check ticker format |
| FRED (St. Louis Fed) | US rates, inflation, **risk-free rate for Sharpe** | Free key | Keep the key out of the repo |
| National Bank of Kazakhstan | Official tenge rates, base rate | Website | Official vs market rate: **say which** |
| KASE | Kazakhstani stocks and the KASE index | Website | Liquidity, missing days |
| Bureau of National Statistics | Kazakhstan CPI inflation | Website | Monthly: **align dates** |
| CoinGecko | Crypto prices | Free demo key | Trades at weekends |
| Alpha Vantage | Stocks, FX | Free key | Low daily call limit |

*Source note in brief:* real-life figures from Yahoo Finance adjusted close pulled 25 Sep 2026 (GLD 2025, BTC-USD 2021–22, Kaspi 19 Sep 2024), RFE/RL (tenge float) and Reason (Enron). Nothing in the brief is investment advice.

---

## Agent notes (converter's analysis — not part of the brief)

**Hard constraints an agent must never violate when helping with GA1**
- No arithmetic on returns in screen code (`app.py`/`app.R`). All formulas → pure functions in core. Violation caps Methods at half and fails check 6.
- No API keys anywhere in the repo; `.env` + `.gitignore`.
- No methods beyond Weeks 1–8 (no optimisation, no frontier, no trading signals/backtests, no forecasts, no ML). They earn nothing and dilute the 3-page note.
- Raw data files are immutable; every transformation lives in code.
- Synthetic data only inside tests and labelled.

**Easy-to-miss requirements**
- Every one of the ≥4 concepts needs **both** a visible feature **and** a test — the product card table enforces this mapping.
- ≥3 of the ≥8 tests must use **hand-calculated** expected values, and those hand calculations must appear in the NOTE annex.
- Honesty panel must list **dates dropped in joins** and a **survivorship note** — commonly forgotten.
- Offline mode must not only work but **announce** that it is using saved data.
- Each series needs an official cross-check on **≥2 dates** (documented in `DATA.md`).
- Mixed KZT/USD series must show the conversion explicitly.
- Reuse of the Week 4 X-Ray must be declared in **both** README and AI_USE.md, and the product must add ≥2 Weeks 5–8 concepts and a different question.

**Points logic worth exploiting**
- 7 of 20 points (Checking 4 + Practical 3) depend directly on the eight acceptance checks → run all eight as a pre-submission script.
- "App does not run from README" zeroes Practical usefulness → test on a clean environment (fresh venv / clean clone) before submitting.

**Ambiguities to resolve with the instructor (not answered by the brief)**
- Exact final submission date (only "after Week 8, announced on Teams").
- Whether "one command" may include an install step (e.g. `pip install -r requirements.txt && streamlit run app.py`).
- Syllabus §§6.2, 6.5, 7, 9.2–9.6 are referenced but not included here; the agent does not have their text.

**Forward-compatibility (important):** GA2 and the Final reuse this repository. GA2 adds a "Rule Lab" page to this product and requires a lagged-signal backtest, a risk-free rate for cash, and costs. Designing the GA1 core with clean, parameterised data loading (input path/settings not hard-coded) and a risk-free series already available will reduce later rework — while still keeping trading rules **out** of the GA1 deliverable itself.
