# CONTRIBUTIONS.md (syllabus 9.4)

Team: Maira Tasmagambetova [student ID] · Vildana [surname, student ID] · Gaukhar [surname, student ID]
Track 8 (own idea), approved by the instructor in writing on [2026-09-15].

## How commits map to people

Commits from the GitHub account `tasmagambetovamaira-commits` (earlier shown as "Майра") are Maira's.
Vildana and Gaukhar worked as co-authors through the shared GitHub account `qimclaudesub-tech`,
shown on commits as `Co-authored-by: qimclaudesub-tech`.

## Commit record (from `git log`)

| Date | Commit | Author | Co-author |
|---|---|---|---|
| 17.10 | Add data.py: download ENPF unit values from API | Maira | — |
| 17.10 | data.py: add CPI and deposit rate readers, monthly dataset | Maira | — |
| 17.10 | Fill AI_USE.md | Maira | — |
| 18.10 | CPI with 2021, window Apr-2021 | Maira | — |
| 18.10 | Add hand calculations (Apr-2021 window) | Maira | Vildana & Gaukhar |
| 18.10 | Add core.py: all formulas as pure functions | Maira | Vildana & Gaukhar |
| 18.10 | AI_USE: add core.py entry | Maira | Vildana & Gaukhar |
| 18.10 | Add 15 known-answer tests (3 hand-calculated, 1 real-data) | Maira | Vildana & Gaukhar |
| 18.10 | AI_USE: add tests entry | Maira | Vildana & Gaukhar |
| 18.10 | Add Streamlit app: headline M2, chart, comparison, honesty panel, offline mode | Maira | Vildana & Gaukhar |
| 18.10 | AI_USE: add app.py entry | Maira | Vildana & Gaukhar |

## Who did what (in our own words)

| Member | What they did (including work outside Git: idea, data research, hand calculations, checks, NOTE) | Owns at the demo (can explain and change live) | Share of work |
|---|---|---|---|
| Maira Tasmagambetova | [1–3 lines] | `data.py`; `app.py` and the honesty panel | [ 33,3% ] |
| Vildana Davletgildeeva | [1–3 lines] | `core.py`: returns, real_returns, cagr, annual_vol, max_drawdown; hand tests 1–2 | [33,3 % ] |
| Gaukhar Sovetova | [1–3 lines] | `core.py`: sharpe, sharpe_se, m_squared, beta_alpha_r2, rebalanced vs buy-and-hold; hand test 3 | [ 33,3% ] |

All three of us used AI as recorded in AI_USE.md and checked its output as described there.

We confirm that this record is accurate.

Signed: Maira Tasmagambetova ____  Vildana Davletgildeeva ____  Gaukhar Sovetova ____   Date: [2026-10-18 ]

---

## Final phase — responsibilities (transcribed verbatim from the team's "docs/brief/Product Card - contribution.pdf", pages 3–4)

<!-- Text written by the team; only the formatting is Markdown. The table above (GA1, 2026-10-18) is kept as it was. -->

### 1. Sovetova Gauhar

**Main responsibility: Research Design and Product Analysis**
- Defined and documented the research question and the main purpose of the project.
- Worked on the product concept and user requirements.
- Reviewed the investment strategy and its connection to the pension system in Kazakhstan.
- Participated in defining the evaluation criteria and benchmark portfolios.
- Prepared and reviewed the Product Card.
- Coordinated the overall consistency between the research question, methodology, and final product.

**Individual understanding:** Can explain the research question, the purpose of the application, the selected benchmark, and why minimizing volatility and preserving real returns are important for pension savings.

### 2. Tasmagambetova Maira

**Main responsibility: Financial Methodology and Manual Calculations**
- Worked on the mathematical explanation of the selected portfolio strategy.
- Prepared manual calculations for the toy example.
- Checked portfolio returns, volatility, and inflation-adjusted returns using independent calculations.
- Reviewed the optimization logic and portfolio-weight constraints.
- Participated in preparing and checking the backtesting methodology.
- Verified selected numerical outputs against hand calculations.

**Individual understanding:** Can explain how portfolio returns and volatility are calculated, how inflation affects real returns, and how to verify the optimizer's output manually.

### 3. Davletgildeyeva Vildana

**Main responsibility: Data, Regulatory Constraints and Validation**
- Reviewed the data sources used in the project.
- Checked the availability and consistency of historical pension portfolio data.
- Reviewed the role of the National Bank of Kazakhstan and private investment portfolio managers.
- Examined the regulatory restrictions relevant to pension portfolio transfers and allocation.
- Participated in defining the train, validation, and test periods.
- Reviewed the backtesting results and identified data limitations and potential sources of bias.

**Individual understanding:** Can explain the data sources, the role of inflation data, the regulatory constraints, and why historical data limitations matter when evaluating an investment strategy.

### Joint Responsibilities

All team members are responsible for:
- Understanding the overall research question and methodology.
- Reviewing the final application and its outputs.
- Participating in the interpretation of results.
- Preparing for the project demonstration.
- Being able to explain the main calculations and limitations without using AI.

