# RULE_CARD.md — B1 (team text, FROZEN 2026-12-11, tag `freeze-w13`)

Scope: the ORIGINAL B1 research rule — pfe.core.strategy, the "B1" block of the Strategy tab, the Rule Lab and the
evidence pack E1–E8. The Strategy tab calculator (Pension Advisor) follows RULE_CARD_ADVISOR.md
(B1 — Updated Rule Card, docs/brief/B1_Updated_Rule_Card.pdf); B1 is kept as the research rule for comparison.

Source: docs/brief/B1 — Rule Card- Investment Strategy.docx.pdf, written by the team (transcribed unchanged except
where marked "Note"). Frozen at gate G2 (tag `freeze-w13`); any later change is declared in DECISIONS.md and
counted as a trial. Fields R3–R5 and R8 are RED: written by the team without AI.

R1. Question
Inflation-Aware Minimum Variance Pension Allocation under Regulatory Constraints.
How should pension savings be allocated between the National Bank of Kazakhstan and private investment portfolio managers to minimize portfolio volatility and preserve purchasing power under regulatory constraints?
Main objectives of the strategy: risk minimization; inflation protection; regulatory compliance.

R2. Universe and data (source, frequency, dates, price type)
Include: НБ РК (ENPF), BCC Invest, Alatau City Invest, Centras Securities, Halyk Finance.
Halyk Global Markets — excluded (contract is over). Tansar Capital — temporarily excluded (little data).
We exclude Tansar not because the company is worse than the others, but because there is not enough data to make a reliable risk assessment. Excluding HGM from the entire historical sample limits the study to the current composition of management and creates the risk of survivorship bias.
Period April 2021 – August 2026; monthly; 65 observations; pension returns: ENPF API unit values; inflation: Bureau of National Statistics; minimum history 24 months.
Risk-free rate: NBK base rate (DECISIONS #19). Note: B1 says "NBK deposit rate as proxy"; instructor feedback F1 forbids a deposit rate even as the risk-free rate, so the team kept the base rate (decision 2026-11-27) — the team should update B1 and the Product Card.

R3. Signal (formula at close of t)
To determine the optimal distribution of savings, we use four main methods.
3.1 Rolling look-back — 24 months: we analyse the previous two years to make a decision for the next year. The main parameter is 24 months; additionally we check 12 and 36 months.
3.2 Ledoit–Wolf shrinkage — risk estimate: to determine the weights we need the volatility of the managers and the relationship between their returns. We have little historical data; this method reduces covariance estimation errors and potentially gives more stable weights. Sample covariance is used for comparative testing.
3.3 Historical real mean: instead of forecasting returns and inflation separately, we compute the historical real return r_real = (1 + r_nominal) / (1 + π) − 1 and use the average monthly real return over the previous 24 months as the expected real return. It is simple and transparent and needs no separate inflation model.
3.4 Inflation-constrained minimum variance (Markowitz): σ_p = √(wᵀΣw), w = weights of the managers, Σ = covariance matrix. Our goal is the minimum nominal volatility among the permissible portfolios with a non-negative expected real return.

R4. Position held in t + 1 for each signal value, including the "out" position
The weights of the managers are determined by mathematical optimization, not manually. Constraints: the weights sum to 100%, negative weights are prohibited, borrowed funds are not used, legislative restrictions are observed.
Possible outcomes (illustration only): A — 100% НБ РК; B — НБ РК 60%, BCC 20%, Alatau 10%, Centras 5%, Halyk Finance 5%; C — BCC 30%, Alatau 25%, Centras 25%, Halyk Finance 20%; D — BCC 100%. The actual distribution depends on the optimization and the legal availability of transfers.
Fallback rule — Do Nothing: if no feasible portfolio meets the inflation constraint, we retain the current allocation. We should not force the user to transfer savings if the model cannot offer a suitable solution.

R5. Timing (information → decision → return)
Regulatory-constrained conditional rebalancing. Sequence: obtain the published historical data for the previous 24 months; assess risk and expected real return; determine target weights; verify legal permissibility and the need for rebalancing; rebalance or do nothing; holding period; annual reassessment.
Three clocks: information time (when the data became available), decision time (when the new weights are calculated), execution time (when the transfer is actually completed). The change of company is limited by law: no monthly forced rebalancing, and a new position is never applied to a return that is already known. Between transfers the weights drift with the managers' returns.
The exact execution delay and the criterion for rebalancing have not yet been approved.
Note (frozen settings, DECISIONS #55): execution delay = 0 months (weights decided at the close of t are held from t + 1);
rebalancing criterion = every annual decision is executed whenever its target weights differ from the drifted weights
(no threshold); no feasible split = Do Nothing (the drifted weights are kept).

R6. Benchmark and why
100% НБ РК — the main "Do Nothing" scenario. Equal-weight portfolio — tests the benefit of optimization over simple diversification. Global minimum variance — tests the added value of the inflation constraint.

R7. Parameters and ranges allowed
Look-back 24 months (robustness 12 and 36); covariance Ledoit–Wolf (comparison: sample covariance); expected return: historical real mean; risk objective: nominal volatility; inflation constraint: expected real return ≥ 0; fallback: Do Nothing; rebalancing: regulatory-constrained conditional.
Costs: management fees are already in the unit values (net returns), not deducted again; no separate transfer fee identified (base case 0%, needs legal verification); stress 0.1% and 0.5%. One-way turnover ½·Σ|w_new − w_old|; net return = gross − c · turnover, only when weights change.
Split (24/12/12/17): warm-up Apr 2021 – Mar 2023; train Apr 2023 – Mar 2024; validation Apr 2024 – Mar 2025; test Apr 2025 – Aug 2026.
Research basis: Markowitz (1952); Ledoit & Wolf (2004), Honey, I Shrunk the Sample Covariance Matrix; Jagannathan & Ma (2003); DeMiguel, Garlappi & Uppal (2009); On the Limits of Hedging Inflation Risk in Investment Portfolios (DNB WP 858); Do Pension Funds Beat Inflation? (Ann. Oper. Res., 2025).

R8. When we drop the rule (decided now)
Dual-objective refusal + statistical evidence. The strategy must achieve two economic objectives: strategy nominal volatility < NBRK nominal volatility; strategy net real CAGR ≥ 0%. If at least one goal is not achieved, the strategy does not fully fulfil the dual economic objective. Statistical significance is assessed separately with the Sharpe difference and its confidence interval: if the interval includes zero, a statistically significant advantage has not been established. With a short sample it is necessary to distinguish economic efficiency from the statistical reliability of the results.
