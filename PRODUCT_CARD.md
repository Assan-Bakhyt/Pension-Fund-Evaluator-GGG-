<!-- Transcribed verbatim from the team's "docs/brief/Product Card - contribution.pdf" (pages 1–2). Text written by
the team; only the formatting is Markdown. One note by Claude Code at the end (not part of the team's card). -->

# Product Card – Pension Fund Evaluator Kazakhstan

**Team:**
- Sovetova Gauhar
- Tasmagambetova Maira
- Davletgildeyeva Vildana

**Track:** Quantitative Investment Management
**Twist:** Inflation-aware minimum-variance pension allocation under Kazakhstan regulatory constraints.

## User

A Kazakhstan resident who has pension savings in the Unified Accumulative Pension Fund (UAPF/ENPF) and wants to understand how different investment portfolio managers may affect the risk and purchasing power of their pension savings.

## Research Question

How should pension savings be allocated between the National Bank of Kazakhstan and private investment portfolio managers to minimize portfolio volatility and preserve purchasing power under regulatory constraints?

## Decision It Supports

The application helps users compare pension portfolio allocation alternatives and evaluate whether a diversified allocation may reduce risk while maintaining positive real returns. It also shows when the available evidence does not justify changing the current allocation.

## Headline Number

Annualized portfolio volatility (%), calculated from monthly KZT returns over the selected evaluation period.

Additional indicators include:
- Net real CAGR (%)
- Maximum drawdown (%)
- Sharpe ratio
- Sortino ratio
- Portfolio weights (%)

## Benchmark

The primary benchmark is a portfolio allocated 100% to the National Bank of Kazakhstan (NBRK).

## Course Concepts Used

| Concept | Week | Feature on Screen | Test with Known Answer |
|---|---|---|---|
| Portfolio weights and diversification | Week 4 | Allocation of pension savings across managers | Verify that weights sum to 100% |
| Portfolio variance and volatility | Week 4 | Portfolio risk comparison | Calculate portfolio variance manually using a small covariance matrix |
| Inflation-adjusted real returns | Week 5 | Real return and purchasing-power comparison | Recalculate real return using the Fisher equation |
| Sharpe and Sortino ratios | Week 5 | Risk-adjusted performance indicators | Recalculate ratios from a short series of monthly returns |
| Portfolio optimization and constraints | Weeks 7–9 | Minimum-variance allocation under restrictions | Verify non-negative weights and regulatory limits |

## Data Contract

| Series | Source / Ticker | Currency | Frequency | Adjusted? | Official Cross-check |
|---|---|---|---|---|---|
| Pension manager unit values | ENPF investment portfolio data / API | KZT | Monthly | Unit values, not market-price adjusted | ENPF official website |
| Inflation | Bureau of National Statistics of Kazakhstan, CPI | KZT | Monthly | Not applicable | BNS official publications |
| National Bank deposit rate | National Bank of Kazakhstan | KZT | Monthly | Not applicable | NBK official statistics |

**Data period:** April 2021 – August 2026, subject to availability of complete observations for each portfolio manager.

## One Hand Calculation We Will Reproduce in a Test

For a selected month, calculate the real return from nominal return and inflation:

Real Return = (1 + Nominal Return) / (1 + Inflation) − 1

The manually calculated result will be compared with the application's output.

**Important limitation:** Historical returns and optimized weights are not forecasts or guarantees of future pension performance. The application is an analytical tool, not personalized investment advice.

---

*Note by Claude Code (not part of the team's card):* the code uses the **NBK base rate** as the risk-free rate, not the deposit rate named in the Data Contract (F1, DECISIONS #37; DATA.md §3, §3b). The team decides whether to change the card's wording or the code.
