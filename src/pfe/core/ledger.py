"""
pfe/core/ledger.py — CORE LAYER: one row of the forward ledger (Final §3.2, dossier D5).

From the freeze on, every time new data arrive the frozen rule B1 states, before anyone sees the next month:
  signal   — the target weights the rule would choose NOW, from the latest `lookback` months (views.strategy_today);
  position — the weights held under the annual schedule: the last decision month (every `rebalance_every`
             months from config.STRATEGY first_decision) whose weights are already in force, and its date.
The ledger never evaluates performance: it only records what the rule said and when, so the months after the
freeze can be judged later against a record that could not have been edited with hindsight.
Pure function: pandas in, dict out (the CSV is written by scripts/forward_ledger.py).
"""

import pandas as pd

from pfe.core import strategy as st, views

HEADER = ["date", "data_through", "signal", "position", "commit_hash",            # Final §3.2 columns
          "rule_version", "status", "position_since", "next_decision", "real_return_est", "note"]


def fmt_weights(w: dict) -> str:
    """{'NBRK': 0.55, 'BCC': 0.45} -> 'NBRK=0.5500;BCC=0.4500' (largest first, zeros left out)."""
    items = sorted(((k, v) for k, v in w.items() if v > 1e-12), key=lambda kv: (-kv[1], kv[0]))
    return ";".join(f"{k}={v:.4f}" for k, v in items)


def entry(rets: pd.DataFrame, pi: pd.Series, benchmark: str, cfg: dict, date: str, commit: str) -> dict:
    """The ledger row for the data in `rets` (rows = months up to the latest available, columns = universe)."""
    last = rets.index[-1]
    today = views.strategy_today(rets, pi, benchmark, list(rets.columns), cfg, 1.0)
    every = cfg["rebalance_every"]
    first = pd.Period(cfg["first_decision"], freq="M")
    held = st.decision_months(first, last - 1 - cfg["execution_delay"], every)   # weights in force by `last`
    run = st.simulate(rets, pi, benchmark, held, "constrained", cfg["lookback"], cfg["min_history"],
                      cfg["covariance"], cfg["execution_delay"], cfg["real_floor"]) if held else None
    if run and run["decisions"]:
        d = run["decisions"][-1]
        position = d["weights"] if d["feasible"] else {benchmark: 1.0}
        since = d["effective"]
    else:
        position, since = {benchmark: 1.0}, None
    nxt = (held[-1] + every) if held else first
    return {"date": date, "data_through": str(last),
            "signal": ("" if today["feasible"] else "DO_NOTHING ") + fmt_weights(today["weights"]),
            "position": fmt_weights(position), "commit_hash": commit, "rule_version": cfg.get("version", ""),
            "status": "FEASIBLE" if today["feasible"] else "DO_NOTHING", "position_since": since or "",
            "next_decision": str(nxt), "real_return_est": f"{today['real_return']:.6f}"
            if today.get("real_return") is not None else "", "note": ""}
