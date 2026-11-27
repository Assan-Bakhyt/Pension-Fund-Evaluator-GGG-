# METHODS.md — every formula behind the screens

All inputs are monthly decimals (0.01 = 1%). Code: `src/pfe/core/`. Conventions follow the QIM slides: sample SD (n − 1), annualise with √12, CAGR geometric, Sharpe on excess returns.

## Returns and growth (`metrics.py`)
- Return: r_t = UV_t / UV_{t−1} − 1 (UV on the 1st of month t+1 = end of month t).
- Real return: (1 + r) / (1 + π) − 1, π = CPI(prev. month = 100) / 100 − 1.
- Risk-free (since GA2): NBK base rate y, monthly = (1 + y)^(1/12) − 1, y = time-weighted average of the daily rate in the month.
- Cumulative: ∏(1 + r) − 1. CAGR: (1 + cumulative)^(12/n) − 1. Wealth: W_t = W_{t−1}(1 + r_t).
- Calendar-year return: ∏(1 + r) over the months of the year (partial years flagged).

## Risk (`metrics.py`)
- Volatility: SD(r, n−1) × √12. Drawdown: W / max(W so far, start) − 1; max drawdown = its minimum.
- Recovery time: months from the bottom of the deepest fall until W is back at the previous high (none = not yet).
- Rolling 12-month return: ∏(1 + r) over the last 12 months − 1; rolling volatility: SD of the last 12 months × √12.
- Historical VaR(5%): the 5% quantile of monthly returns (linear interpolation); CVaR: mean of returns ≤ VaR; worst month: min r.
- Risk level: Low (vol < 4%), Moderate (4–8%), Elevated (≥ 8%) — DECISIONS #21.

## Risk-adjusted (`metrics.py`, `inference.py`)
- Sharpe: mean(r − rf) / SD(r − rf) × √12. SE (Lo): √12 · √((1 + SR_m²/2) / n), SR_m = SR/√12.
- M² alpha vs ENPF/NBK: Sharpe(IPM) × σ(ENPF excess) + 12·mean(rf) − 12·mean(r_ENPF). On screen also: the manager's return at ENPF's risk = M² + 12·mean(r_ENPF).
- Real M² (Compare page): the same formula with the manager, ENPF and the risk-free rate all converted to real terms, (1 + x) / (1 + π) − 1, same months.
- "For specialists" table (GA1, each fund on its own months in the window, nominal): Sharpe ± SE, Sortino, beta / R² of excess returns on ENPF's (95% CI), correlation, tracking error SD(r − b)·√12, information ratio, months above the risk-free rate, lag-1 autocorrelation.
- Part transfer (GA1 Week 8): share w moved once (buy-and-hold) vs reset to w every month (rebalanced); diversification benefit = w·σ_m + (1 − w)·σ_b − σ_mix.
- Paired circular block bootstrap (M², E2): resample blocks of 6 consecutive months of the PAIR (manager, ENPF, rf) with wrap-around, 2 000 draws, fixed seed; 90% percentile interval; two-sided p = 2·min(P(d* ≤ 0), P(d* ≥ 0)).
- Multiple comparisons: five managers vs ENPF at once → Holm step-down on the bootstrap p-values; "beyond chance" only if the Holm p < 0.10. Plain reading: "within the range chance alone could produce" otherwise.

## Backtest (`backtest.py`, GA2)
- position_t = signal_{t−1} (lagged); gross_t = pos_t·r_in,t + (1 − pos_t)·r_out,t (r_out = ENPF/NBK or the risk-free rate).
- cost_t = c·|pos_t − pos_{t−1}| (first month free); net = gross − cost.
- Time in market = mean(pos); switches = months with a change; turnover/yr = Σ|Δpos| / years (DECISIONS #23).
- Break-even c = mean(gross − benchmark) / mean(|Δpos|) (DECISIONS #24).
- E7 noise benchmark: E[max SR of N zero-skill rules] ≈ σ_SR·[(1 − γ)Φ⁻¹(1 − 1/N) + γΦ⁻¹(1 − 1/(N·e))], γ = 0.5772 (Bailey & López de Prado) — check against the Week 11 slides.

## Forecast (`forecast.py`, F5 — SCENARIO)
- History: the manager's and ENPF's monthly returns and CPI inflation on their common months.
- 10 000 paths, seed 20261118; each path = 12-month blocks of consecutive historical months drawn at random with wrap-around (joint for the three series).
- Today's balance B: share s to the manager, 1 − s to ENPF/NBK. Each month: balances × (1 + r), then contribution c_t = salary × OPV rate × P_t is credited to ENPF/NBK (P_t = simulated price level: contributions constant in real terms).
- Real value = nominal / P_t.
- Breakdown of the median: investment growth per path = final balance − today's balance − that path's contributions (real: − salary × rate × months); the page shows the median of each part (they add up only approximately). Output: P5/P25/P50/P75/P95 every 12 months and at retirement, nominal and real.
- Known answer: zero volatility, constant monthly r → B(1 + r)^n + c·((1 + r)^n − 1)/r (`closed_form_future_value`).
- Wording: "in 90% of simulated scenarios the balance ends between P5 and P95" — never a probability statement about the future.

## Eligibility (`eligibility.py`, product v3 §3)
- Input: the register entry (`config/ipm_registry.yaml`), age, sex (male / female / unspecified), date (default today).
- Order: closed to new transfers (date ≥ `status_since`) → age ≥ the limit for the sex → sex unspecified and female limit ≤ age < male limit: `depends_on_sex` → a limit exists but no age was entered: `age_unknown` → `age_limits: TODO`: `unknown_restriction` → no return series: `no_data` → available. ENPF/NBK is always available. No minimum-sufficiency threshold.
- Summary counts (available / age / closed / depends on sex) over the IPMs in the register.

## Common window (`views.common_window`, product v3 §4)
- Months = ENPF/NBK ∩ base rate ∩ CPI ∩ every ticked fund; end = the last such month; start = max(first such month, end − preset + 1).
- `limited_by` = the ticked fund with the latest first month, reported only when it moves the start later than ENPF/NBK alone would.
- Every line, metric, M² interval (Holm over the ticked managers) and the risk screen use this window.

## Pension mix (`mix.py`, product v3 §5) — HYPOTHETICAL
- Weights: the saver types % per private manager; the core converts to shares wᵢ, checks wᵢ ≥ 0, Σwᵢ ≤ 1 and that no locked manager (age limit, closed, no data) has wᵢ > 0; ENPF/NBK gets 1 − Σwᵢ.
- Buy-and-hold (default): Wᵢ(t) = wᵢ · Π_{τ≤t}(1 + rᵢ,τ); W(t) = Σ Wᵢ(t); r_mix,t = W(t)/W(t−1) − 1 (W(0) = 1).
- Annual rebalancing (core only for now): after every 12 months the parts are reset to wᵢ · W(t).
- Metrics on r_mix with the GA1 formulas: CAGR, volatility, max drawdown, recovery, Sharpe ± SE, real CAGR; M² vs ENPF/NBK with the paired circular block bootstrap of the Compare page.
- Diversification effect = Σ wᵢ σᵢ − σ(mix) (annualised, starting weights). 0 when all parts are identical; > 0 when they do not move together.
- Contribution of part i in ₸ = amount · (Wᵢ(T) − wᵢ); the contributions add up to the total gain.
- Window: the common window of the ticked funds and every fund with a weight (§Common window).

## Honesty panel (Compare page)
- Months of the window dropped for the chosen manager = months where the manager, ENPF, CPI or the base rate is missing (`metrics.align_window`); months after the window end with unit values but no CPI / base rate yet are listed separately.

## Composition (`views.py`, F7)
- Share of class k = Σ amounts of the ENPF categories mapped to k / Σ all amounts, at the latest reporting date; currency shares likewise; check: both totals equal.

## Strategy B1 (`strategy.py`) — inflation-aware minimum variance under regulatory constraints
- Universe: ENPF/NBK + IPMs in the register except "closed to new transfers" (HGM); a fund is held only with ≥ 24 months of returns up to the decision month (Tansar excluded by data). For a saver today: also only funds open to them (age limits).
- Decision at the close of month t (annually from 2023-03), from the 24 previous monthly returns (t included):
  - Σ = Ledoit–Wolf (2004) covariance of NOMINAL returns: δ·F + (1 − δ)·S, S = sample covariance (÷T), F = constant-correlation target (F_ii = s_ii, F_ij = r̄√(s_ii s_jj)), δ = max(0, min(1, κ/T)), κ = (π − ρ)/γ (paper, Appendix B). Comparison: sample covariance (n − 1).
  - μ_i = mean over the window of (1 + r_i)/(1 + π) − 1 (historical real mean).
  - w = argmin wᵀΣw s.t. Σw = 1, w ≥ 0, μᵀw ≥ 0 — solved exactly by enumerating the funds held and the state of the μ constraint (KKT linear systems), keeping the feasible solution with the lowest variance. GMV benchmark: the same without μᵀw ≥ 0. Equal weight: 1/N of the eligible funds.
  - No feasible w → Do Nothing (keep the current, drifted allocation).
- Position: new weights from month t + 1 (+ execution delay, 0 until the team approves one); between decisions w_{i,t+1} = w_{i,t}(1 + r_{i,t})/(1 + r_{p,t}). The saver starts at 100% ENPF/NBK.
- Turnover (one-way) = ½·Σ|w_new − w_old|; net return = gross − c·turnover in the transfer month; c ∈ {0, 0.1%, 0.5%}.
- Measures (Product Card): headline = annualised volatility SD·√12; net real CAGR; max drawdown; Sharpe ± SE (base rate); Sortino. R8 objectives: vol(strategy) < vol(100% ENPF/NBK) and real CAGR ≥ 0; statistics: paired block-bootstrap interval of the Sharpe difference.
- Today's split (Strategy page): the same decision at the latest month; expected volatility √(wᵀΣw)·√12 with the same Σ (ENPF/NBK: √Σ_bb·√12); expected real return (1 + μᵀw)^12 − 1.
- Test period (2025-04 – 2026-08) is excluded from every backtest until the team opens it (`config.TEST_OPENED`).
