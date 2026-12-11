# ASSUMPTIONS.md — model assumptions (not law, not data)

Every assumption is a choice of the model. Data come from `data/raw/` (DATA.md); legal facts from
`config/pension_rules.yaml` (each with `source`, `as_of`, `verified`). A change to any line below is recorded in
DECISIONS.md.

## Research rule B1 (frozen at `freeze-w13`, `RULE_CARD.md`, `config.STRATEGY`)
| Assumption | Value | Where | Decision |
|---|---|---|---|
| Look-back for estimates | 24 months | `config.STRATEGY` | #38, #55 |
| Covariance | Ledoit–Wolf, constant correlation | `strategy.ledoit_wolf_cc` | #38 |
| Expected real return | historical mean of exact real returns | `strategy.real_mean` | #38 |
| Decision dates | every March from 2023, executed next month (delay 0) | `config.STRATEGY` | #40, #55 |
| Rebalancing | on any change of target weights | `config.STRATEGY` | #55 |
| Costs | 0 / 0.1 / 0.5% per unit of one-way turnover | `config.COSTS` | #40 |
| Risk-free rate | NBK base rate, (1 + y)^(1/12) − 1 | `pfe.data.enpf` | #37 |
| Unit values | net of manager fees (ENPF method, to be confirmed) | DATA.md | — |
| Bootstrap | circular blocks of 6 months, 2 000 draws, seed 20261118, 90% | `config.py` | #20, #52 |

## Strategy calculator ("Compare yourself", `RULE_CARD_ADVISOR.md`, `config/advisor_demo.json`)
| Assumption | Value | Decision |
|---|---|---|
| Expert stress shocks (private down, NBK down, market crisis) | rule card R7 table | #46 |
| Currency shock | 5th percentile of monthly USD/KZT changes 2021-04 – 2026-08 | #46 |
| Projection | 24 months, fund growth = geometric mean of the window, new OPV to NBK at month-end | #46, #48 |
| Scenario inflation / USD move | sliders, defaults 10% / −10% | #46 |
| Ties | first grid point | #61 |

## Personalized Strategy ("My strategy", `config/advisor_demo.json` → `personal`, METHODS §P)
| Assumption | Value | Decision |
|---|---|---|
| Real discount rate r | 3% | #58 (brief #61) |
| Income haircut k on future contributions | 0.70 | #58 |
| Real growth of contributions | 0 (constant in today's prices) | #58 (brief #59) |
| Risk capacity | RC = 0.2 + 0.8·HCR | #58 |
| Risk tolerance | mean of three answers scored 0 / 0.5 / 1 | #58 (brief #60) |
| Glide path c(H) | (3; 0), (5; 0.30), (10; 0.55), (13; 0.80), (20; 0.90), (30; 1) | #58 |
| Cap per private manager | 40% | #58 (brief #62) |
| "Almost all saved" | HCR ≤ 0.10 and H ≤ 5 years | #58 |
| Benchmark margin | Δμ > 0 (annual arithmetic) | #58 (brief #63) |
| Buffer before the automatic return to NBK | 0.5 month | #58 |
| Real filter applies | when ≥ 13 months to retirement | #58 |
| Ties | lower σ → smaller stress loss → lower HHI → first grid point | #58 (brief #64) |
| OPV cap above 425 000 ₸ a month | applied with a warning while the fact is unverified | #58 |

Sensitivity of the personal assumptions: `annex/personal_sensitivity.csv` (T-15, DECISIONS #59).
