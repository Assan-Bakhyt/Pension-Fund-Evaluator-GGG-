"""
T-15 of the brief: short sensitivity of the Personalized Strategy (dossier D5 appendix, DECISIONS #58).

  python scripts/personal_sensitivity.py        # -> annex/personal_sensitivity.csv

The five control clients of the brief (part 4.4; men, no loss limit, NBK share chosen by the model) on the same
inputs as the screen (app.py: last 24 common months, Ledoit–Wolf, stress matrix, eligibility, retirement rule).
One assumption changes at a time:
  r 1/3/5% × k 0.5/0.7/1 · glide-path nodes ±0.1 · private cap 25/40/100% · real-filter horizon 0/13/24 months ·
  Δμ margin 0 / 0.5 / 1 p.p. a year.
Per row: s, binding term, weights, investment_decision, rule, PWD = ½Σ|w_alt − w_base| (target weights of the
variant against the base); DS per client = share of variants with the base decision (printed, and the column
same_decision). Reads only the offline snapshot data/raw/.
"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

import app  # noqa: E402  (the screen's own inputs, so the table matches what the tab shows)
from pfe.core import advisor, profile  # noqa: E402
from pfe.data import enpf, registry  # noqa: E402

OUT = ROOT / "annex" / "personal_sensitivity.csv"
TODAY = "2026-12"
# age, S, monthly OPV, RT (each answer)
CLIENTS = [("21y", 21, 150_000, 40_000, 1.0), ("40y", 40, 3_000_000, 40_000, 0.5), ("52y", 52, 6_000_000, 50_000, 0.5),
           ("58y_new", 58, 200_000, 30_000, 0.5), ("58y_saved", 58, 15_000_000, 40_000, 1.0)]


def variants(base):
    yield "base", "base", base
    for r in (0.01, 0.03, 0.05):
        for k in (0.5, 0.7, 1.0):
            if (r, k) != (base["real_rate"], base["income_haircut"]):
                yield "r_k", f"r={r:.0%} k={k}", {**base, "real_rate": r, "income_haircut": k}
    for shift in (-0.1, 0.1):
        nodes = [[h, min(1.0, max(0.0, c + shift))] for h, c in base["glide_nodes"]]
        yield "glide", f"nodes{shift:+.1f}", {**base, "glide_nodes": nodes}
    for cap in (0.25, 1.0):
        yield "cap", f"cap={cap:.0%}", {**base, "private_cap": cap}
    for h in (0, 24):
        yield "h_min", f"h_min={h}", {**base, "real_filter_min_months": h}
    for th in (0.005, 0.01):
        yield "margin", f"dmu>{th * 100:.1f}pp", {**base, "benchmark_margin": th}


def rows() -> list:
    estimates, _, usd, fx, _ = app._advisor_data()
    shocks = advisor.shock_matrix(app.ADVISOR_DEMO, usd, fx["shock"])
    returns = app._personal_returns(enpf.snapshot_signature())
    rule = registry.fact(app.RETIREMENT_FACT)
    out = []
    for name, age, savings, opv, rt in CLIENTS:
        ret = profile.years_to_retirement(age, "male", rule)
        statuses = app.eligibility(age, "male", None)["statuses"]
        allowed = [statuses[k]["allocatable"] for k in advisor.PRIVATE]
        contrib = profile.contribution_summary("opv", opv, True, None, False, 0.10)
        inp = profile.inputs(savings=savings, contribution=contrib, years=ret["years"], months_left=ret["months"],
                             answers=[rt] * 3, limit=None, nbrk=None, current=None)
        base_w = base_d = None
        for group, label, params in variants(app.PERSONAL):
            r = profile.personal(estimates, shocks, usd, returns, inp, params, allowed, TODAY,
                                 [app.RETIREMENT_FACT])
            w = r["weights"]
            if group == "base":
                base_w, base_d = w, r["investment_decision"]
            pwd = None if w is None or base_w is None else 0.5 * sum(abs(a - b) for a, b in zip(w, base_w))
            rp = r["risk_profile"]
            out.append({"client": name, "group": group, "variant": label, "hcr": rp["hcr"], "s": rp["s"],
                        "limited_by": "+".join(rp["limited_by"]),
                        "sigma_target": (r.get("target_volatility") or {}).get("sigma_target"),
                        **{k: (None if w is None else w[i]) for i, k in enumerate(advisor.FUNDS)},
                        "investment_decision": r["investment_decision"], "rule": r["decision_rule"],
                        "pwd": pwd, "same_decision": r["investment_decision"] == base_d})
    return out


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    df = pd.DataFrame(rows())
    OUT.parent.mkdir(exist_ok=True)
    df.to_csv(OUT, index=False, float_format="%.6f")
    print(f"{OUT.relative_to(ROOT)}: {len(df)} rows")
    for client, g in df.groupby("client", sort=False):
        alt = g[g["group"] != "base"]
        print(f"  {client:10s} DS = {alt['same_decision'].mean():.2f}   max PWD = {alt['pwd'].max():.2f}   "
              f"decisions: {', '.join(sorted(set(g['investment_decision'].astype(str))))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
