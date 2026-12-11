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

## §A Strategy tab calculator (`advisor.py`, Pension Advisor 2.0) — NBK share + objective + stress limit
Rules: `RULE_CARD_ADVISOR.md` (B1 — Updated Rule Card, `docs/brief/B1_Updated_Rule_Card.pdf`). The original B1 rule (`RULE_CARD.md`, section above) is kept for comparison; its Ledoit–Wolf estimator and real mean are reused unchanged.
- Funds: NBRK, Halyk Finance, Centras, BCC Invest, Alatau City Invest — the rule card's universe (R2) and stress table (R7), `advisor.FUNDS`. Every calculation compares it with the register (`advisor.outside_universe`): an open register manager outside it is listed under the result with its months of returns (now Tansar; HGM is closed). One with ≥ 24 months is flagged for the team, which extends R2 and R7; a test fails until then. The calculator never adds a fund without its expert shocks. A private manager the saver cannot transfer to (`eligibility`: age limit) gets weight 0 and is listed with the register's reason.
- Shrinkage note: with 24 monthly returns of five funds the Ledoit–Wolf intensity is δ = 1 on the current data, so Σ̂ is the constant-correlation target itself (sample variances, one average correlation); the sample covariance stays the comparator.
- The window ends at the latest month with all five funds and CPI, so today's estimate uses months of the closed B1 test period (2025-04 – 2026-08). It is the live forward signal, never evidence for the rule (as DECISIONS #41); the screen says so.
- Inputs from the official snapshot (`data/raw/`): the last 24 consecutive monthly returns common to the five funds and CPI, r = UV_t/UV_{t−1} − 1 (end month = the latest month all five and CPI have); μ_nom = mean × 12; Σ̂ = Ledoit–Wolf covariance of nominal monthly returns (`strategy.ledoit_wolf_cc`: S ÷ n, constant-correlation target, δ = max(0, min(1, κ̂/n))) × 12 — sample covariance (n − 1) only as the sensitivity comparator; μ_real = mean of (1 + r)/(1 + π) − 1 over the same months (`strategy.real_mean`, official CPI; a missing CPI month stops the calculation); g = (UV_end/UV_start)^(1/24) − 1 (projection growth). USD share d_i = USD assets / all assets in the latest ENPF currency structure.
- Feasibility (R4): transfer constraints (age limits, closed managers) AND wᵀμ_real ≥ 0 (real-return floor, all five objectives, also for a = 100%) AND S_worst ≥ −L if a limit is chosen. No feasible grid point → INFEASIBLE, action Do Nothing: no target weights, no allocation, currency block or projection (the actual allocation is not known to the calculator), and `breach` names the constraint no point meets (`real_floor`, `loss_limit`, or both when each is attainable alone but not together).
- No private manager open to the saver (all locked by the register or age): at a = 100% the single portfolio 100% NBK is tested against the usual filters (real floor, limit); at a < 100% the remainder cannot be placed → INFEASIBLE / Do Nothing with breach `no_manager`, decided before the weight grid is built (`candidates` = 0; otherwise `candidates` = number of grid points tested).
- Not enough data (status DATA_MISSING, HTTP 503, `advisor.DataGap`): a series a required calculation needs is missing — fund returns in the 24-month window, CPI in that window, an official USD/KZT month-end in the reference period (changes on calendar months, so a missing rate is never bridged by a two-month change), a fund's currency structure, or one common reporting date of the five currency structures (needed by every candidate's currency stress). The calculation does not run; this is never INFEASIBLE. The page names the series and months.
- The actual window is shown under the result; `latest_return_month` (last month with all five funds) later than the window's end means the newer returns wait for CPI.
- Comparisons (R6), always reported: 100% NBK (benchmark; nominal return, historical real mean annualised (1 + μ_real)^12 − 1, real return at the saver's inflation, volatility, worst stress, whether it meets the floor) and the same objective / NBK share / managers / window / covariance / grid / stresses / limit without the real-return floor (a labelled comparison, never the recommendation if it breaks the floor).
- Weights: w_NBRK = a (the saver's NBK share, 0–100% in 1-point steps), w_i = (1 − a)·q_i, q on a 5-point grid inside the private part (q ≥ 0, Σq = 1).
- Portfolio: μ_p = Σ w_i μ_i; σ_p = √(wᵀΣw); stress S_s = Σ w_i s_{i,s} for four scenarios: private managers fall, NBK falls, market crisis (expert shocks in `config/advisor_demo.json`) and the historical currency stress s_FX × d_i; S_worst = min_s S_s; loss in ₸ = B·max(−S_worst, 0).
- Currency structure of the saver (same numbers as the Portfolios page, `views.currency_shares`): d_i,c = assets of fund i in currency c / all its assets (ENPF currency structure); d_c = Σ w_i d_i,c for KZT, USD and every other currency, amount = B·d_c. Full precision, rounded only on screen. Complete only when every held fund has a structure and all share one date; otherwise the screen says the data are insufficient and the currency effect is not computed.
- Historical currency stress (NBK official USD/KZT, `nbk_usd_kzt.xlsx`): K_t = rate on the 1st of month t+1 (= end of month t); s_t = K_t/K_{t−1} − 1 over the rule card's reference period only, 2021-04 – 2026-08 (month-ends 2021-03 – 2026-08, 65 changes; `config/advisor_demo.json` fx_stress.start/end); s_FX = 5th percentile of s_t (numpy linear interpolation = Excel PERCENTILE.INC), horizon 1 month. If the official series does not cover every month of the period, no value is computed (the API answers 503) — no substitute. The same s_FX and the same d_USD feed the strategy choice (cards and limit) and the Portfolio block.
- USD/KZT effect (saver's slider s, default −10%, inflation slider default 10% — rule card R7 demo values; scenario view only, they do not change the floor or the shock): B_USD = B·d_USD; ΔB = B·d_USD·s; B_after = B + ΔB. Direct effect only: asset prices, other currencies and hedging are held fixed.
- Limit L (0/5/10/20%, or none = "don't know"): keep grid points with S_worst ≥ −L. Objective among the feasible points: protection = max S_worst; minimum volatility = min wᵀΣ̂w; risk balance = min Σ(RC_i − 1/n)², RC_i = q_i(Σ̂_U q)_i / qᵀΣ̂_U q with Σ̂_U the private managers' block of the Ledoit–Wolf matrix; maximum return = max wᵀμ_nom; equal = min Σ(q_i − 1/n)². n = number of private managers open to the saver. Ties: first grid point — provisional, the tie-break is not yet approved (rule card R8); execution delay and rebalancing threshold are open too.
- Cards: the same objective, limit and real-return floor at NBK 100/75/50/25/0%; an infeasible card shows Do Nothing and its breach.
- Real return (1 + μ_p)/(1 + π) − 1 (π typed by the saver).
- Retirement (fact `retirement_age_return_to_nbk`, men 63 / women 61; savings return to NBK 10 working days before): a saver at or above the age is refused; months left = (retirement age − age) × 12 in whole years of age.
- OPV cap (fact `opv_income_cap`): OPV = 10% of income, income capped at 50 MZP, so OPV_max = rate × 50 × MZP (2026: 0.10 × 50 × 85 000 = 425 000 ₸ a month). A typed OPV above OPV_max is refused; every month of the projection uses min(OPV_t, OPV_max).
- Projection (a scenario, labelled as such on screen): starts in the current calendar month; horizon = min(24, months left); each month every balance × (1 + g_i), g_i = the fund's geometric monthly growth over the 24-month window (the rule card does not define the scenario return yet — K8 of the 2026-12-03 review), then the month's OPV is added to NBK (OPV × (1 + growth) from the chosen month on, never above OPV_max). After 12 months (or at the horizon if sooner) and at the horizon: NBK share and the transfer from NBK that brings the private funds back towards the target weights, min(max(B_NBK − target_NBK, 0), Σ deficits), split in proportion to the deficits.
- **Expected return (#63, brief #72).** Arithmetic mean of monthly returns; this tab shows 12·μ, the Personalized Strategy (§P) shows (1 + μ)^12 − 1. Neither is a CAGR nor a promise; realised paths (B1, evidence) use geometric CAGR.

## §D Fresh Series Drill (`core/drill.py`, `data/csv_loader.py`, `scripts/run_drill.py`) — Final F5, DECISIONS #49–#50
- The rule is B1 exactly as above (config.STRATEGY, COSTS, bootstrap); nothing is fitted on the drill file.
- Levels: the last observation dated in calendar month M is the level of M (daily, weekly or monthly input; quarterly/annual refused). Returns r_M = L_M / L_{M−1} − 1 on consecutive calendar months only (a missing month gives no return, never a two-month return). `--first-is-previous-month-end`: values dated the 1st are the previous month's end (ENPF convention).
- Universe = the Do Nothing holding (first column) + the file's series, on the months of the file where the holding, inflation and the risk-free rate all exist. Cash as the holding earns rf each month.
- Constant rates given as flags: monthly = (1 + y)^(1/12) − 1, as for the base rate.
- Windows: warm-up = first 24 aligned returns; first decision = last warm-up month; then annually. Evaluated window = every later month (needs ≥ 12, else DATA_MISSING); E4 = its three thirds and the whole; E5 neighbours 12/24/36 and the sample covariance; E2 = paired circular block bootstrap of the Sharpe difference (block 6, 2000 draws, seed 20261118, 90%).
- Undefined Sharpe: zero SD of excess return (a riskless holding) → Sharpe = 0/0, reported as undefined, not as a number.
- Outputs (`evidence/drill/<stem>/`): settings.json (every input, flag, source and the file's sha256), problems.csv, computed.json, evidence_table.md, chart.svg (growth of 100 on the same window as the table), result_card_template.md (verdict words left blank for the team).

## §L Forward ledger (`core/ledger.py`, `scripts/forward_ledger.py`) — Final §3.2, DECISIONS #51
- signal = B1 target weights from the latest 24 months on the snapshot (`views.strategy_today`); "DO_NOTHING NBRK=1.0000" when no split is feasible.
- position = target weights of the last annual decision already in force (decision months from 2023-03 every 12 months, effective t + 1); `position_since` = its effective month; `next_decision` = the next decision month.
- real_return_est = (1 + μᵀw)^12 − 1 with the signal's weights (historical real mean, not a forecast).
- A row depends only on months ≤ data_through (test `test_the_row_does_not_depend_on_months_after_data_through`).

## §S Bootstrap block-length sensitivity (`views.m2_block_sensitivity`, `scripts/bootstrap_sensitivity.py`) — DECISIONS #52
- For blocks b ∈ {1, 3, 6, 12}: `m2_table` on the Compare screen's default window with the same draws, seed, level and Holm family; managers with ≥ 24 own months in the window. The point estimate does not depend on b; only the interval, p and p_Holm do. b = 6 equals the screen (test).

## §P Personalized Strategy (`core/profile.py`, objective `personal` of `POST /api/advisor`) — DECISIONS #58–#59
Queue 1 of `docs/brief/PFE_TZ_Personalized_Strategy.md` (part 4). Parameters: `config/advisor_demo.json` → `personal` (model assumptions, not law). Estimates, stresses and the 5-point grid are those of §A (`advisor.estimate`, `advisor.shock_matrix`, `advisor.portfolio_metrics`); B1 and the five objectives are unchanged.
- **Inputs.** Only OPV: savings S ≥ 0 and monthly OPV C (typed, or 10% of the salary; not employed → C = 0). C above the legal maximum (opv_income_cap, unverified) is capped with a warning; once the fact is verified it is refused (422 `opv_cap`). Contributions are constant in today's prices (real growth 0).
- **Horizon.** H = retirement age − age (whole years, `pension_rules.yaml`); sex not given → both ages, the smaller H. H ≤ 0 → PAYOUT, no calculation.
- **Human capital.** PV_C = k·12C·(1 − (1+r)^−H)/r, r = 3% real, k = 0.70; HCR = PV_C/(S + PV_C); C = 0 → 0, S = 0 → 1, both 0 → DATA_MISSING. RC = 0.2 + 0.8·HCR. RT = mean of three answers scored 0 / 0.5 / 1. c(H): linear between the nodes (3; 0), (5; 0.30), (10; 0.55), (13; 0.80), (20; 0.90), (30; 1), flat outside. **s = min(RC, RT, c(H))**; `limited_by` = every term equal to the minimum. Known answers: the brief's five control clients (`tests/test_profile.py`).
- **Grids.** Base grid: every 5-point portfolio of NBK, HF, Centras, BCC, Alatau (10 626 rows), no weight on a manager closed to the client (`eligibility`), each private manager ≤ 40%. Selection grid: the base grid (NBK share "auto") or, with a manual NBK share a (0–100%, step 5), w = (a, (1−a)q) over the §A private grid, each private ≤ 40%.
- **Target.** σ_min = lowest σ of the base grid; σ_maxret = σ of the base-grid portfolio with the highest wᵀμ (ties as below); σ_target = σ_min + s(σ_maxret − σ_min). σ = √(wᵀΣ̂w) with Σ̂ the annual Ledoit–Wolf matrix.
- **Filters** (selection grid, never relaxed): (1) real floor wᵀμ_real ≥ 0 when min(24, months to retirement) ≥ 13; (2) worst stress ≥ −L; (3) recovery: constant weights over the longest unbroken common history of the funds held, V₀ = 100, DD_t = V_t / max V − 1; an episode runs from a peak to the month it is regained; D_obs = max(longest finished episode, age of the open one) < months to retirement − 0.5.
- **Choice.** Among σ ≤ σ_target and all filters: max wᵀμ (monthly arithmetic mean; shown as (1+μ)^12 − 1). Ties: lower σ → smaller stress loss → lower HHI Σw² → first grid point. Nothing passes → INFEASIBLE, Do Nothing, `breach` names the conditions no portfolio meets alone.
- **Decision table** (first match): 1 PAYOUT · 2 DATA_MISSING · 3 INFEASIBLE · 4 KEEP_ENPF if HCR ≤ 0.10, H ≤ 5 and 100% NBK passes the filters · 6 KEEP_ENPF if NBK passes and Δμ = 12(μ_strategy − μ_NBK) ≤ 0 · 7 TRANSFER_CAUTION if NBK fails a filter · 8 TRANSFER_CAUTION if Δμ > 0 but the chosen portfolio is in an open drawdown or the result relies on an unverified legal fact · 9 TRANSFER. 100% NBK is always reported with its filters.
- **Current split** (optional): TO = ½Σ|w_target − w_current|, amount TO × S (not a cost). KEEP_ENPF targets 100% NBK. `action` = DO_NOTHING when INFEASIBLE or TO = 0, else TRANSFER.
- **Sensitivity (T-15).** `scripts/personal_sensitivity.py` → `annex/personal_sensitivity.csv`: the five clients under r × k, glide nodes ±0.1, cap 25/40/100%, real-filter horizon 0/13/24, Δμ margin 0/0.5/1 p.p.; PWD = ½Σ|w_alt − w_base|, DS = share of variants with the base decision.

