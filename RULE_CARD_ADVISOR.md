# RULE_CARD_ADVISOR.md — B1 — Updated Rule Card (Pension Advisor, the Strategy tab)

# Source: docs/brief/B1_Updated_Rule_Card.pdf, written by the team (transcribed unchanged; formulas in plain text).
# This card applies to the Strategy tab calculator (Pension Advisor, pfe.core.advisor, POST /api/advisor).
# The ORIGINAL B1 research rule stays in RULE_CARD.md (pfe.core.strategy, Rule Lab, evidence E1–E8) for comparison.
# Fields R3–R5 and R8 are RED: written by the team without AI.

R1. Research Question
Preference-Based Pension Allocation under Stress and Regulatory Constraints.
Given the saver's chosen allocation to the National Bank of Kazakhstan (NBK), how should the remaining pension savings be distributed among eligible private investment portfolio managers (IPMs) to meet the saver's selected objective and any specified stress-loss limit, while accounting for uncertainty in future returns, assessing purchasing power, and respecting applicable regulatory constraints?
Цели — учесть предпочтения пользователя, оценить риск и покупательную способность и обеспечить проверку применимых ограничений. Advisor предназначен для первой вкладки существующего Pension Evaluator. B1 сохраняется как исходное исследовательское правило для сопоставления.

R2. Investment Universe and Data
The main universe comprises NBK-managed ENPF assets, BCC Invest, Alatau City Invest, Centras Securities, and Halyk Finance. Halyk Global Markets is excluded from the current allocation universe under the archived registry status. Tansar Capital is temporarily excluded from optimisation because its return history is below the minimum requirement. Confirm transfer eligibility at the decision date. Applying a current universe retrospectively can introduce survivorship bias.
Use monthly KZT returns from ENPF unit values. Under the repository convention, the first day of the following month represents the previous month-end. Exclude pre-transfer placeholder values and incomplete months. Use common observed months for included managers. The main optimisation requires 24 complete monthly returns.
B1 phases: warm-up April 2021 – March 2023 (24 months); train April 2023 – March 2024 (12); validation April 2024 – March 2025 (12); test April 2025 – August 2026 (17); total April 2021 – August 2026 (65).
Use monthly CPI from Kazakhstan's Bureau of National Statistics. Where a risk-free proxy is required for GA2 metrics, use the NBK policy rate. Obtain currency composition from the existing Portfolios data using source precision and a common reporting date. Use official NBK USD/KZT rates for the currency stress.
Окно в 24 месяца определяет данные, доступные на дату решения. Разбиение 65 месяцев определяет этапы исследования. Депозитный ряд GA1 сохраняется в архиве, в GA2 прокси безрисковой ставки — базовая ставка НБРК.

R3. Signal
Returns and covariance. At each decision date, use the latest 24 complete, common monthly returns available at that date. Retain 12- and 36-month lookbacks for B1 sensitivity checks.
  r_i,t = UV_i,t / UV_i,t−1 − 1;  μ_i^nom = (1/n) Σ_t r_i,t;  μ_i^real = (1/n) Σ_t ((1 + r_i,t) / (1 + π_t) − 1)
UV_i,t is manager i's month-end unit value, π_t is realised monthly CPI inflation, and n is the number of monthly observations. The latest 24-month arithmetic real mean determines the real-return floor. For the display scenario use (1 + R^nom) / (1 + π^scenario) − 1 on a common horizon.
Use Ledoit–Wolf covariance of nominal monthly returns as Advisor's primary estimator. Use sample covariance for sensitivity analysis.
  S_ij^sample = 1/(n − 1) Σ_t (r_i,t − r̄_i)(r_j,t − r̄_j);  Σ̂ = (1 − δ) S + δ F
  F_ii = S_ii, F_ij = ρ̄ √(S_ii S_jj) (i ≠ j);  σ_p,ann = √12 · √(wᵀ Σ̂ w)
In the B1 shrinkage implementation, S uses denominator n, F is the constant-correlation target, and δ = max(0, min(1, κ̂/n)) is estimated by the Ledoit–Wolf procedure. The plain sample-covariance comparator uses n − 1. w contains all manager weights, including NBK.
Stress and objectives. Let s_i,j be manager i's return under scenario j. Apply the same scenario inputs to all candidate portfolios.
  S_j(w) = Σ_i w_i s_i,j;  S_worst(w) = min_j S_j(w)
For currency, K_t is month-end official USD/KZT, d_i,USD is the reported USD share of manager i, and D_USD = Σ_i w_i d_i,USD. Compute
  s_t = K_t / K_t−1 − 1;  s_FX = Q_0.05(s_t);  S_FX = D_USD · s_FX
Rank only feasible candidates under the chosen objective:
  Maximin — maximise S_worst(w)
  Minimum Variance — minimise wᵀ Σ̂ w
  Maximum Return — maximise wᵀ μ̂^nom
  Risk Parity — minimise Σ_i (RC_i − 1/m)² within the IPM sleeve
  Equal Weight — minimise Σ_i (q_i − 1/m)² within the IPM sleeve
Here m is the number of eligible IPMs, q contains private-sleeve weights, Σ̂_U is the private covariance submatrix, and for positive sleeve variance RC_i = q_i (Σ̂_U q)_i / (qᵀ Σ̂_U q).
Режим Risk Parity сближает вклады в риск, Equal Weight — денежные доли. Фильтр реальной доходности действует для всех пяти целей. Слайдер инфляции показывает сценарий покупательной способности и не меняет допуск.

R4. Position and Weight Identification
Fix the user-selected NBK share a. For a < 1, enumerate non-negative IPM sleeve weights in increments of five percentage points within that sleeve.
  w_NBK = a;  w_i = (1 − a) q_i;  Σ_{i∈IPM} q_i = 1
Total weights sum to 100%. Prohibit short positions and leverage. Ineligible IPMs receive zero target weight. For a = 1 the only candidate is 100% NBK and remains subject to the feasibility checks. Require applicable transfer constraints and
  wᵀ μ̂^real ≥ 0;  S_worst(w) ≥ −L if a stress-loss limit L is selected.
Fallback — Do Nothing. If no feasible candidate is found on the grid at the selected NBK share, report Infeasible and recommend no transfer. Retain the actual allocation if known. With unknown actual allocation issue no target weights. Label any illustrative alternative that breaches a constraint and identify the breach. Any change to the selected share or stress limit requires a new calculation.
Например, если пользователь задал 25% НБРК и ни один вариант для оставшихся 75% не прошёл фильтры, текущие веса сохраняются. Выбранная доля НБРК не становится фактической долей автоматически.

R5. Timing and Rebalancing
Use regulatory-constrained conditional rebalancing. Reassess annually from information published by the decision date. Advisor can recalculate immediately when inputs change. Distinguish information time, decision time, and execution time. Apply new weights only to returns earned after execution. Until then retain and track the drift of actual holdings.
In the contribution scenario, credit new mandatory contributions to NBK at month-end, after investment growth. Let B_i,t be the closing balance, C_i,t the contribution, and r_i,t the applicable scenario return. At the horizon, with total balance B_T = Σ_i B_i,T, estimate a transfer from NBK as
  B_i,t = B_i,t−1 (1 + r_i,t) + C_i,t;  D_i = max(0, w_i^target B_T − B_i,T)
  X = min(max(0, B_NBK,T − a B_T), Σ_{i∈IPM} D_i)
X is a scenario estimate. It describes a one-way transfer from the NBK surplus to IPM shortfalls, which may leave residual deviations from target.
  TO = ½ Σ_i |w_i^target − w_i^actual|;  r^net = r^gross − c · TO
Use TO for a fully executed transition. For partial execution measure realised one-way turnover. Retain 0%, 0.1%, 0.5% per unit of turnover as sensitivity cases. Separate modelled investment performance from incremental transfer costs. The repository treats unit-value returns as net of management fees, subject to confirmation of the source methodology. The 0% transfer-cost case is a modelling assumption.
Порог ребалансировки и задержка исполнения пока открыты. При отсутствии допустимой цели действует Do Nothing.

R6. Benchmark and Comparison
For each selected Advisor objective report two comparisons:
1. 100% NBK, the primary pension portfolio benchmark.
2. The same selected objective without the real-return floor, keeping the selected NBK share, eligible managers, observation window, covariance estimator, candidate grid, stress scenarios and any stress-loss limit fixed.
Use consistent periods, cost assumptions and metrics. Report weights, estimated nominal and real return, volatility, and worst stress. If only the second run is feasible, label it as a comparison and retain Do Nothing in the main recommendation. If both runs are infeasible, report both statuses.
The original B1 research references remain 100% NBK, equal weight across eligible managers, and global minimum variance without the real-return floor.
Вторая строка сравнения показывает эффект обязательного фильтра. Реальная доходность рассчитывается и показывается в обоих вариантах. 100% НБРК — стандартный бенчмарк, а Do Nothing сохраняет фактический портфель.

R7. Parameters and Ranges
Lookback: 24 complete common monthly returns. B1 checks 12 and 36 months.
Covariance: Ledoit–Wolf primary, sample covariance for sensitivity.
NBK share: user-selected, 0%–100% in the demo. Presets 0%, 25%, 50%, 75%, 100%.
IPM grid: 5 percentage points within the private sleeve.
Real-return floor: expected historical real return ≥ 0 for all five objectives.
Stress-loss limit: 0%, 5%, 10%, 20%, or no numerical limit in the demo.
Stress horizon: one month for all four scenarios.
FX calibration: fifth percentile of monthly USD/KZT changes, April 2021 – August 2026 reference period, linear inclusive interpolation.
Reassessment: annual. Advisor also recalculates when inputs change.
Cost sensitivity: 0%, 0.1%, 0.5% per unit of one-way turnover.
Historical evaluation: 24 warm-up, 12 train, 12 validation, 17 test months.
Expert shocks (IPM fall / NBK fall / market crisis): NBK −2% / −10% / −8%; Halyk Finance −8% / −4% / −12%; Centras Securities −15% / −5% / −15%; BCC Invest −6% / −3% / −9%; Alatau City Invest −10% / −5% / −12%.
The first three shocks are hypothetical monthly scenarios. For the fourth, the full reference sample uses 66 month-end observations from March 2021 through August 2026, yielding 65 monthly changes. Use linear interpolation equivalent to Excel PERCENTILE.INC at 0.05. At earlier historical decision dates use only rates already available at those dates. The numerical percentile remains to be calculated.
Слайдеры инфляции и USD/KZT служат для сценарного просмотра. Их стартовые значения в демо — 10% и −10% соответственно. Они не задают исторический фильтр или шок.

R8. Refusal Condition and Evaluation
If no candidate on the weight grid satisfies the constraints at the saver's selected NBK share, report Infeasible and apply Do Nothing under R4. The comparison without the real-return floor does not qualify as the recommended allocation if it breaches the floor.
Retain B1's dual economic criterion. Realised nominal volatility must be lower than that of 100% NBK, and realised net real CAGR must be non-negative. For Advisor, assess each mode against its chosen objective. Report its realised return, real CAGR, and volatility separately from forward-looking estimates and specified stress results. Passing the estimated real-return floor at decision time does not determine realised real CAGR.
Evaluate statistical evidence separately using a confidence interval for the Sharpe difference against 100% NBK. If the interval includes zero, report that statistical superiority has not been established. This assesses backtest evidence separately from eligibility of an individual Advisor result.
Open implementation parameters: the execution lag, minimum deviation or turnover threshold for a transfer, and tie-break between feasible portfolios with the same objective value remain open. Verify applicable transfer rules and actual fees before execution. No holdout-performance result or numeric FX shock is asserted in this card.
Project references: original B1 Rule Card: Investment Strategy (R1–R8), Pension Evaluator repository documentation and archived GA2 decisions, ENPF investment disclosures and unit values, Bureau of National Statistics CPI, and official NBK exchange rates. The original Rule Card attributes mean–variance optimisation to Markowitz (1952) and covariance shrinkage to Ledoit and Wolf (2004).
