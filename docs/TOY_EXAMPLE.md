# Toy example — the rule B1 by hand (GA2 B2)

Written by Claude Code with the instructor's permission (AI_USE.md, 2026-12-11). Every number below is checked by
`tests/test_toy_backtest.py` (and the mix example by `tests/test_mix.py::test_two_asset_toy_mix_hand_computed`).
SYNTHETIC data. Redo it on paper before the defence: it needs only + − × ÷.

## Data

Two funds: **N** (ENPF/NBK — the saver starts with 100% here) and **A** (a private manager). Inflation is 0, so the
real return equals the nominal return. Look-back 3 months (the real rule uses 24); one decision at the close of March.

| Month | N | A | |
|---|---|---|---|
| Jan 2024 | 1% | 4% | look-back window |
| Feb 2024 | 3% | 0% | look-back window |
| Mar 2024 | 2% | 5% | look-back window — decision at the close |
| Apr 2024 | 1% | 5% | first month held |
| May 2024 | 0% | −10% | weights have drifted |

## Step 1 — signal (close of March, only Jan–Mar is known)

- Means: N = (1 + 3 + 2)/3 = **2%**, A = (4 + 0 + 5)/3 = **3%**.
- Deviations from the mean (in %): N −1, +1, 0; A +1, −3, +2.
- Sums (× 10⁻⁴): N·N = 1 + 1 + 0 = **2**; A·A = 1 + 9 + 4 = **14**; N·A = (−1)(+1) + (+1)(−3) + 0·2 = **−4**.
  Variances and covariance are these sums ÷ 3; the common ÷ 3 cancels in the weights.
- Ledoit–Wolf: with two funds the constant-correlation target uses the one correlation there is, so the target
  equals the sample matrix and shrinkage changes nothing.
- Minimum variance for two funds: w_N = (s_AA − s_NA) / (s_NN + s_AA − 2·s_NA) = (14 + 4) / (2 + 14 + 8) = 18/24 = **75%**, w_A = **25%**.
- Real-return floor: 0.75·2% + 0.25·3% = 2.25% ≥ 0 → met. **Signal: N 75%, A 25%.**

## Step 2 — position (lagged)

The weights are decided with March's return already known, so they are first held in **April** (t + 1). March's
return is never earned with the new weights — that would be look-ahead.

## Step 3 — April: transfer, cost, return

- One-way turnover = ½·(|0.75 − 1| + |0.25 − 0|) = ½·0.5 = **0.25** (a quarter of the money moves).
- Gross return = 0.75·1% + 0.25·5% = 0.75% + 1.25% = **2%**.
- With a cost of 0.5% per unit of turnover: 2% − 0.5%·0.25 = **1.875%** (cost only in the month of the transfer).

## Step 4 — May: drift, no new transfer

- Money after April (start 100): N 75·1.01 = 75.75; A 25·1.05 = 26.25; total **102**.
- Weights held in May: N 75.75/102 = **74.26%**, A 26.25/102 = **25.74%** (they drift; no transfer, no cost).
- May: N 75.75·1.00 = 75.75; A 26.25·0.90 = 23.625; total **99.375** → May return 99.375/102 − 1 = **−2.57%**
  (not 0.75·0% + 0.25·(−10%) = −2.5%: the weights had drifted towards A).
- Over April–May: **100 → 99.375** with the rule; **100 → 101** staying 100% in N.

## Step 5 — Do Nothing

Same returns, inflation 4% a month: every real mean is negative (N: 1.02/1.04 − 1 ≈ −1.9%; A: 1.03/1.04 − 1 ≈ −1.0%),
so no mix has a real mean ≥ 0 → **no feasible split → Do Nothing**: 100% N, no transfer, April return = 1%.

## Toy mix (Strategy/Mix page, buy-and-hold)

60% ENPF (E), 40% A, 1 000 000 ₸. Month 1: E +1%, A +10% → 606 000 + 440 000 = 1 046 000 → **+4.6%**.
Month 2: E +2%, A −5% → 618 120 + 418 000 = 1 036 120 → 1 036 120/1 046 000 − 1 = **−0.94%** (not −0.8%: A's share
had grown to 42%). Gain by part: E 18 120 ₸, A 18 000 ₸, total 36 120 ₸.
