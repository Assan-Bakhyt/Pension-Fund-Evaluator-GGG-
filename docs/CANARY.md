# Canary tests — why they catch look-ahead (GA2 B2)

Written by Claude Code with the instructor's permission (AI_USE.md, 2026-12-11).

**Look-ahead** = using information in a decision before it was available, e.g. choosing this month's weights with this
month's return. A backtest with look-ahead looks far better than anything a saver could have done. A *canary* is a
test that dies (fails) as soon as such a leak exists, like the canary in a coal mine.

| Test | What it does | Why a leak would make it fail |
|---|---|---|
| `test_canary.py::test_position_is_the_previous_months_signal` | The position in month t + 1 must equal the signal computed at the close of t | A leaking engine would hold the signal in the same month t |
| `test_canary.py::test_a_signal_that_sees_the_same_month_does_not_get_a_perfect_result` | Feeds a "cheating" signal: in = 1 exactly in the months where the risky asset beat cash. Used in the same month it would be perfect (Sharpe > 1.2, the brief's alarm level) | Our engine lags it by a month, so it earns an ordinary Sharpe < 1.2. If the engine leaked, it would earn the perfect result and the test fails |
| `test_canary.py::test_changing_the_future_does_not_change_past_positions` | Replaces every return from month 150 on with a −50% crash | Positions and returns before month 150 must be identical. If any past decision changed, it must have seen the future |
| `test_strategy.py::test_changing_the_future_does_not_change_past_weights` | Same idea for B1's engine: a −30% crash after the second decision | Both decisions and every weight up to the second decision must be unchanged |
| `test_strategy.py::test_weights_never_earn_their_own_decision_month` | Weights decided at the close of t | The first month in the run must be t + 1 |
| `test_drill.py::test_canary_changing_the_future_does_not_change_past_decisions`, `test_drill_file.py::test_canary_future_months_cannot_change_past_decisions`, `test_forward_ledger.py::test_the_row_does_not_depend_on_months_after_data_through` | The same "perturb the future" check on the drill series and on the forward ledger | Same reasoning, on the new file and on the live signal |

The two ideas to remember: **(1)** a decision made at the close of month t may use returns up to t and is earned
from t + 1; **(2)** changing the future must not change the past — if it does, the past "knew" the future.
