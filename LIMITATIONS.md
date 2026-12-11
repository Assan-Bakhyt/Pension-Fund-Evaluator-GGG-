# LIMITATIONS.md — what the product and the evidence cannot do

The dossier (D5) gives the short version; this is the full list. Decisions in DECISIONS.md.

## What the product is not
- Not a forecast and not licensed investment advice; it does not execute transfers. Every number is historical
  data or a labelled scenario.
- It uses only the offline snapshot in `data/raw/` (pulled 2026-11-18; USD/KZT 2026-12-03) and never goes online.
- Input in the Personalized Strategy is typed by the user, not read from an official statement.

## Evidence for B1 (D3)
- **Skill or luck.** Two active decisions (2025-03, 2026-03) and 17 test months; the Sharpe-difference interval
  contains zero (E2). The advantage is in lower volatility, not proven risk-adjusted return.
- **The inflation filter.** Equal weights and the unfiltered minimum-variance portfolio were calmer on the same
  window (E5), so the filter's value is not shown.
- **Inflation spikes.** In such years no portfolio meets the real floor and the rule stops moving money; Do Nothing
  keeps the drifted mix, it does not return savings to NBK.
- **Frictions.** Transfer assumed the month after the decision at zero or flat cost; in practice transfers take
  time and the law limits how often a saver can change manager.
- **Concentration.** After 2025-03 B1 held no NBK; "diversification" over managers is not diversification over assets.
- **Survivorship and short histories.** Halyk Global Markets (closed to transfers) is excluded from the whole
  history; Tansar has too little data to be held; Halyk Finance has returns only from 2023.

## Data and law
- Unit values are treated as net of fees (ENPF method to be confirmed).
- Most legal facts in `config/pension_rules.yaml` and most register entries are `verified: false`; their
  sources are not yet saved in `data/raw/legal/`. While the retirement-age fact is unverified, every transfer of the
  Personalized Strategy is labelled "with caution".
- CPI arrives later than fund returns, so estimates can end a month before the latest returns.

## Strategy calculator and Personalized Strategy
- Expert stress shocks are assumptions (rule card R7), not history; the historical R7-v2 table was not built.
- Estimates rest on 24 months: expected returns are noisy and the covariance shrinkage is at its maximum (δ = 1).
- On today's data 100% NBK fails the real-return floor, so "keep 100% in NBK" never comes out (except at the
  last year before retirement), the volatility scale is narrow (2.85–3.05%) and age changes the weights only a
  little; a manual NBK share ≥ 25% is infeasible for a moderate profile (DECISIONS #59).
- Weights depend mainly on the 40% cap per manager (T-15: PWD up to 0.55); decisions did not change in any variant.
- Not built: statement parsing, PDF report, annual lock, Excel export of the personal result (brief queues 2–3).
