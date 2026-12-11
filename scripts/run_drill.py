"""
Fresh Series Drill (Final F5): run the FROZEN rule B1 on an unseen price CSV in one command.

  python scripts/run_drill.py path/to/new.csv                 # every setting automatic (printed and saved)
  python scripts/run_drill.py new.csv --with-tests            # + canary and known-answer tests on this file
  python scripts/run_drill.py new.csv --price-col "Adj Close" --benchmark cash --rf-annual 4.5 --inflation-annual 3

Only the input path and the documented settings below may change (dossier D4); the rule's parameters come from
src/pfe/config.py (STRATEGY, COSTS, bootstrap) and are never edited for a drill. Writes evidence/drill/<file stem>/:
settings.json, problems.csv, computed.json, evidence_table.md, chart.svg, result_card_template.md, and appends the
configurations of this run to trials_drill.csv (--no-trials for rehearsals on our own fixtures).
"""

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pfe import config  # noqa: E402
from pfe.core import drill, metrics  # noqa: E402
from pfe.core.evidence import finite  # noqa: E402
from pfe.data import csv_loader, trials  # noqa: E402

BOOT = {"block": config.BOOTSTRAP_BLOCK, "draws": config.BOOTSTRAP_DRAWS,
        "seed": config.BOOTSTRAP_SEED, "level": config.CONFIDENCE}
BENCH_NAMES = {"NBRK", "ENPF", "NBK"}
TEST_FILES = ["tests/test_drill_file.py", "tests/test_canary.py", "tests/test_strategy.py", "tests/test_core.py"]


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Fresh Series Drill: the frozen rule B1 on a new CSV")
    p.add_argument("csv", help="input file: a date column and one or more price / unit-value columns")
    p.add_argument("--date-col", help="date column (default: a column named date/дата/…, else the first)")
    p.add_argument("--price-col", action="append", help="price column(s); repeat for a panel "
                                                        "(default: Adj Close, else Close, else every numeric column)")
    p.add_argument("--date-format", help="strptime format, e.g. %%m/%%d/%%Y for US dates")
    p.add_argument("--first-is-previous-month-end", action="store_true",
                   help="monthly values dated the 1st are month-end levels of the previous month (ENPF style)")
    p.add_argument("--benchmark", default=config.DRILL["benchmark"],
                   help="Do Nothing holding: auto | nbk | cash | <column of the file>")
    p.add_argument("--cpi-csv", help="CPI index levels (any frequency, monthly result) for the real-return floor")
    p.add_argument("--inflation-annual", type=float, help="constant annual inflation in %% (documented assumption)")
    p.add_argument("--rf-annual", type=float, help="constant annual risk-free rate in %% (documented assumption)")
    p.add_argument("--currency", default="unknown", help="currency of the series, printed in the result card")
    p.add_argument("--strict", action="store_true", help="stop at the first data error instead of logging it")
    p.add_argument("--no-trials", action="store_true", help="do not append to trials_drill.csv (rehearsals)")
    p.add_argument("--with-tests", action="store_true", help="run canary and known-answer tests on this file")
    p.add_argument("--out", help="output folder (default evidence/drill/<file stem>)")
    return p.parse_args(argv)


# ----------------------------------------------------------------------------- inputs

def snapshot():
    """ENPF/NBK returns, KZ inflation and the NBK base rate from data/raw/ (None if the snapshot cannot be read)."""
    try:
        from pfe.data import enpf
        frame, *_ = enpf.build_monthly_dataset()
    except Exception as exc:                      # noqa: BLE001 — reported, the drill can still run on flags
        print(f"  ! snapshot not readable ({exc}); use --benchmark cash and the --*-annual flags")
        return None
    return {"nbk": metrics.returns(frame[config.BENCHMARK].dropna()),
            "pi": metrics.inflation(frame[enpf.CPI_COL].dropna()),
            "rf": metrics.monthly_rf(frame[enpf.RF_COL].dropna())}


def _overlap(index, *series) -> int:
    keep = pd.Series(True, index=index)
    for s in series:
        keep &= index.isin(s.dropna().index)
    return int(keep.sum())


def choose_inputs(args, series: pd.DataFrame, snap) -> dict:
    """Resolve benchmark, inflation and risk-free rate from the flags (documented, printed, saved)."""
    need = config.STRATEGY["lookback"] + config.DRILL["min_evaluated"]
    idx = series.index[series.notna().any(axis=1)]
    if len(idx) < need:                           # say the real reason before looking for inflation or a benchmark
        raise drill.DrillDataMissing("returns", f"{len(idx)} monthly returns in the file ({idx.min()} – {idx.max()}): "
                                                f"the frozen rule needs {config.STRATEGY['lookback']} for the warm-up "
                                                f"and at least {config.DRILL['min_evaluated']} to evaluate ({need})", idx)
    full = pd.period_range(min(idx.min(), snap["nbk"].index.min()) if snap else idx.min(), idx.max(), freq="M")
    notes = []

    if args.cpi_csv:
        cpi = csv_loader.load_price_csv(args.cpi_csv)
        pi, pi_src = csv_loader.monthly_returns(cpi.levels).iloc[:, 0], f"CPI index file {Path(args.cpi_csv).name}"
    elif args.inflation_annual is not None:
        pi, pi_src = drill.constant_monthly(args.inflation_annual, full), f"constant {args.inflation_annual}% a year (assumption)"
    elif snap and _overlap(idx, snap["pi"]) >= need:
        pi, pi_src = snap["pi"], "official KZ CPI, stat.gov.kz (snapshot data/raw/)"
    else:
        raise drill.DrillDataMissing("inflation", "no inflation for the file's months: the real-return floor needs it. "
                                                  "Add --inflation-annual X (and say so in the result card) or --cpi-csv FILE")

    if args.rf_annual is not None:
        rf, rf_src = drill.constant_monthly(args.rf_annual, full), f"constant {args.rf_annual}% a year (assumption)"
    elif snap and _overlap(idx, snap["rf"]) >= need:
        rf, rf_src = snap["rf"], "NBK base rate (snapshot data/raw/)"
    else:
        rf, rf_src = None, None

    cols = {c.upper(): c for c in series.columns}
    choice = args.benchmark
    if choice == "auto":
        hit = next((cols[n] for n in BENCH_NAMES if n in cols), None)
        if hit and len(series.columns) > 1:
            choice = hit
        elif snap and _overlap(idx, snap["nbk"], pi, snap["rf"] if rf is None else rf) >= need:
            choice = "nbk"
        else:
            choice = "cash"
        notes.append(f"benchmark auto -> {choice}")
    if rf is None:
        if choice == "cash":
            raise drill.DrillDataMissing("risk_free", "cash as the Do Nothing holding needs a rate: add --rf-annual X")
        rf, rf_src = pd.Series(0.0, index=full), "none available: 0 (Sharpe = mean/SD of the raw return)"
        notes.append("risk-free rate set to 0 — say so in the limits")

    if choice == "nbk":
        if not snap:
            raise drill.DrillDataMissing("benchmark", "ENPF/NBK snapshot not readable: use --benchmark cash")
        bench, name, b_src, universe = snap["nbk"], config.BENCHMARK, "ENPF/NBK unit values (snapshot)", series
    elif choice == "cash":
        bench, name, b_src, universe = rf, drill.CASH, f"cash earning the risk-free rate ({rf_src})", series
    elif choice in series.columns:
        if len(series.columns) < 2:
            raise drill.DrillDataMissing("benchmark", f"{choice!r} is the only series: nothing to allocate to")
        bench, name, b_src = series[choice], choice, f"column {choice!r} of the file"
        universe = series.drop(columns=[choice])
    else:
        raise SystemExit(f"--benchmark {choice!r}: use auto, nbk, cash or one of {list(series.columns)}")
    return {"bench": bench, "bench_name": name, "universe": universe, "pi": pi, "rf": rf,
            "sources": {"benchmark": b_src, "inflation": pi_src, "risk_free": rf_src}, "notes": notes}


# ----------------------------------------------------------------------------- outputs (display layer)

def pct(x, d=2, signed=False):
    return "—" if x is None or x != x else (f"{x:+.{d}%}" if signed else f"{x:.{d}%}")


def num(x, d=2):
    return "—" if x is None or x != x else f"{x:.{d}f}"


def evidence_table(res: dict, load_meta: dict, sources: dict, main: dict | None) -> str:
    b, w = res["blocks"], res["window"]
    e1, e2, e3, e5, e8 = b["E1"], b["E2"], b["E3"], b["E5"], b["E8"]
    rows = {"rule (B1, frozen)": e1["rule"], f"benchmark: 100% {res['benchmark']}": e1["benchmark"],
            "equal weight": e1["others"]["equal"], "minimum variance (GMV)": e1["others"]["gmv"]}
    out = [f"# Drill evidence — {load_meta['file']}", "",
           f"Window (rule and every benchmark): **{w['start']} – {w['end']}, {w['months']} months**; "
           f"warm-up {res['plan']['warmup'][0]} – {res['plan']['warmup'][1]} (look-back {config.STRATEGY['lookback']}).",
           f"Benchmark: {sources['benchmark']}. Inflation: {sources['inflation']}. Risk-free: {sources['risk_free']}.",
           "Generated by scripts/run_drill.py — not typed by hand.", "",
           *[line for x in res.get("warnings", []) for line in (f"> **Warning:** {x}.", "")],
           "## E1 Headline", "",
           "| Portfolio | CAGR | Real CAGR | Volatility | Sharpe ± SE | Max drawdown | Share outside benchmark | Transfers | Turnover/yr |",
           "|---|---|---|---|---|---|---|---|---|"]
    for name, r in rows.items():
        out.append(f"| {name} | {pct(r['cagr'])} | {pct(r['real_cagr'])} | {pct(r['vol'])} | "
                   f"{num(r['sharpe'])} ± {num(r['sharpe_se'])} | {pct(r['mdd'])} | {pct(r['share_private'], 1)} | "
                   f"{r['transfers']} | {num(r['turnover_per_year'])} |")
    obj = e1["objectives"]
    out += ["", f"R8 objectives: volatility below the benchmark — **{obj['vol_below_benchmark']}**; "
                f"real CAGR ≥ 0 — **{obj['real_cagr_nonnegative']}**.", "",
            "## E2 Sharpe difference (rule − benchmark)", "",
            f"{num(e2.get('point'))}, {int(e2.get('level', 0.9) * 100)}% paired circular block bootstrap interval "
            f"[{num(e2.get('lo'))}; {num(e2.get('hi'))}] (block {BOOT['block']}, {BOOT['draws']} draws, seed {BOOT['seed']}); "
            f"zero inside: **{e2.get('zero_inside')}**.", "",
            "## E3 Costs (per unit of one-way turnover)", "", "| c | CAGR | Real CAGR | Sharpe | CAGR advantage |", "|---|---|---|---|---|"]
    for lv in e3["levels"]:
        out.append(f"| {pct(lv['c'], 1)} | {pct(lv['cagr'])} | {pct(lv['real_cagr'])} | {num(lv['sharpe'])} | {pct(lv['advantage_cagr'], 2, True)} |")
    out += ["", f"Break-even cost: {pct(e3['break_even_cost'])}" if e3["break_even_cost"] is not None
            else "Break-even cost: — (no transfer, or no gross advantage)", "",
            "## E4 Sub-windows", "", "| Window | Months | Vol rule | Vol benchmark | Sharpe difference |", "|---|---|---|---|---|"]
    for s in b["E4"]["windows"]:
        out.append(f"| {s['window']} ({s['start']} – {s['end']}) | {s['months']} | {pct(s['vol'])} | "
                   f"{pct(s['vol_benchmark'])} | {num(s['sharpe_diff'])} |")
    out += ["", "## E5 Neighbours (look-back; sample covariance)", "", "| Variant | Sharpe | Volatility | Transfers |", "|---|---|---|---|"]
    for k, v in e5["variants"].items():
        out.append(f"| {k} | {num(v['sharpe'])} | {pct(v['vol'])} | {v['transfers']} |")
    out += ["", f"Spread of Sharpe across look-backs: {num(e5['spread'])}.", "",
            "## E6 Windows", "", f"Warm-up {res['plan']['warmup'][0]} – {res['plan']['warmup'][1]}; evaluated (opened once, "
            f"by this run on {b['E6']['test_opened'][0]}) {res['plan']['evaluation'][0]} – {res['plan']['evaluation'][1]}.", "",
            "## E7 Trials", "", f"{len(res['trials'])} configurations evaluated by this run (look-back 12/24/36 with "
            "Ledoit–Wolf, 24 with the sample covariance); all appended to trials_drill.csv.", "",
            "## E8 Downside", "", "| | Worst month | 5% VaR |", "|---|---|---|",
            f"| rule | {pct(e8['rule']['worst_month'])} | {pct(e8['rule']['var'])} |",
            f"| benchmark | {pct(e8['benchmark']['worst_month'])} | {pct(e8['benchmark']['var'])} |", "",
            "## Today's signal (data through the last month)", ""]
    t = res["today"]
    out.append(("Feasible: " if t["feasible"] else "No feasible split — Do Nothing: ")
               + ", ".join(f"{k} {v:.1%}" for k, v in t["weights"].items() if v > 0)
               + f" (window {t['window']['start']} – {t['window']['end']}).")
    if main:
        m = main["E1"]
        out += ["", "## Main series (B1 on the ENPF managers, evidence/computed.json)", "",
                f"Window {m['window']['start']} – {m['window']['end']}: rule volatility {pct(m['rule']['vol'])} vs "
                f"{pct(m['benchmark']['vol'])}; real CAGR {pct(m['rule']['real_cagr'])} vs {pct(m['benchmark']['real_cagr'])}; "
                f"Sharpe difference {num(main['E2'].get('point'))} [{num(main['E2'].get('lo'))}; {num(main['E2'].get('hi'))}]."
                + main_note(main)]
    return "\n".join(out) + "\n"


def main_note(main: dict) -> str:
    """Say why the main-series numbers equal the benchmark when B1 never found a feasible split."""
    dec = main["E1"].get("decisions") or []
    if dec and not any(d.get("feasible") for d in dec):
        return (" (B1 found no feasible split at any decision in this window — Do Nothing, so the rule "
                "is 100% benchmark and the two rows coincide.)")
    return ""


def result_card_template(res: dict, load_meta: dict, currency: str, main: dict | None) -> str:
    """Numbers filled from the run; every verdict word stays blank for the team (RED)."""
    b, w = res["blocks"], res["window"]
    r, bm = b["E1"]["rule"], b["E1"]["benchmark"]
    cost = b["E3"]["levels"][-1]
    m = f" Main series ({main['E1']['window']['start']} – {main['E1']['window']['end']}): Sharpe difference " \
        f"{num(main['E2'].get('point'))} [{num(main['E2'].get('lo'))}; {num(main['E2'].get('hi'))}]." \
        + main_note(main) if main else ""
    return (f"<!-- Drill result card. Numbers generated by run_drill.py; the words in [brackets] are written by the "
            f"team without AI (RED). -->\n"
            f"Rule: B1 (frozen) on {load_meta['file']} ({', '.join(load_meta['price_columns'])}; currency {currency}) vs "
            f"100% {res['benchmark']}, {w['start']}–{w['end']}, monthly.\n"
            f"Result: the rule earned {pct(r['cagr'])} a year against {pct(bm['cagr'])} for the benchmark; volatility "
            f"{pct(r['vol'])} against {pct(bm['vol'])}; maximum drawdown {pct(r['mdd'])} against {pct(bm['mdd'])}; "
            f"net of costs of {pct(cost['c'], 1)} per unit of turnover the CAGR advantage is {pct(cost['advantage_cagr'], 2, True)}; "
            f"break-even cost {pct(b['E3']['break_even_cost'])}.\n"
            f"Verdict: the difference in Sharpe ({num(b['E2'].get('point'))}, interval [{num(b['E2'].get('lo'))}, "
            f"{num(b['E2'].get('hi'))}]) [is / is not] distinguishable from zero.{m}\n"
            f"The rule mainly changes [...]. Survives sub-windows: [yes / no]. Neighbours: [plateau / spike].\n"
            f"Limits: {len(res['trials'])} configurations were run on this file; the evaluated window was opened once "
            f"({b['E6']['test_opened'][0]}); [why the result differs from the main series ...].\n")


def chart_svg(res: dict, title: str) -> str:
    """Growth of 100 for the rule and its benchmarks on the same window (plain SVG, no plotting library)."""
    series = {"rule (B1)": res["runs"]["strategy"]["frame"]["gross"],
              f"100% {res['benchmark']}": res["runs"]["benchmark"]["frame"]["gross"],
              "equal weight": res["runs"]["equal"]["frame"]["gross"], "GMV": res["runs"]["gmv"]["frame"]["gross"]}
    paths = {k: metrics.wealth_path(v, 100.0) for k, v in series.items()}
    colours = {"rule (B1)": "#e8590c", f"100% {res['benchmark']}": "#1c3d6e", "equal weight": "#8a94a6", "GMV": "#2b8a3e"}
    lo = min(float(p.min()) for p in paths.values()) * 0.98
    hi = max(float(p.max()) for p in paths.values()) * 1.02
    W, H, L, R, T, B = 760, 380, 56, 170, 40, 40
    n = max(len(p) for p in paths.values())
    x = lambda i: L + (W - L - R) * i / max(n - 1, 1)                       # noqa: E731
    y = lambda v: T + (H - T - B) * (hi - v) / (hi - lo)                    # noqa: E731
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="sans-serif" font-size="12">',
             f'<rect width="{W}" height="{H}" fill="white"/>', f'<text x="{L}" y="22" font-size="14">{title}</text>']
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        parts.append(f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#e5e7eb"/>'
                     f'<text x="{L - 6}" y="{y(v) + 4:.1f}" text-anchor="end" fill="#555">{v:.0f}</text>')
    idx = next(iter(paths.values())).index
    for i in (0, n - 1):
        parts.append(f'<text x="{x(i):.1f}" y="{H - 14}" text-anchor="middle" fill="#555">{idx[i]}</text>')
    for j, (k, p) in enumerate(paths.items()):
        pts = " ".join(f"{x(i):.1f},{y(float(v)):.1f}" for i, v in enumerate(p))
        parts.append(f'<polyline fill="none" stroke="{colours[k]}" stroke-width="{2.4 if j < 2 else 1.4}" points="{pts}"/>')
        parts.append(f'<text x="{W - R + 8}" y="{T + 16 * j + 4}" fill="{colours[k]}">{k}: {float(p.iloc[-1]):.1f}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


# ----------------------------------------------------------------------------- main

def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args(argv)
    started = dt.datetime.now()
    src = Path(args.csv).resolve()
    out = Path(args.out) if args.out else config.DRILL["out_dir"] / src.stem
    out.mkdir(parents=True, exist_ok=True)
    print(f"Fresh Series Drill — {src.name}  (rule {config.RULE['rule_version']}, frozen parameters from config.py)")

    loaded = csv_loader.load_price_csv(src, args.date_col, args.price_col, args.date_format,
                                       args.first_is_previous_month_end, strict=args.strict)
    pd.DataFrame(loaded.problems, columns=["severity", "line", "column", "message"]).to_csv(out / "problems.csv", index=False)
    print(f"  data: {loaded.meta.get('frequency')} · columns {loaded.meta.get('price_columns')} · "
          f"{loaded.meta.get('first_month')} – {loaded.meta.get('last_month')}")
    for p in loaded.problems:
        where = " ".join(x for x in (f"line {p['line']}" if p["line"] else "", f"[{p['column']}]" if p["column"] else "") if x)
        print(f"  {p['severity']:>7}: {where + ' ' if where else ''}{p['message']}")

    settings = {"input": str(src), "sha256": loaded.meta.get("sha256"), "run_at": started.isoformat(timespec="seconds"),
                "loader": {"date_col": args.date_col, "price_cols": args.price_col, "date_format": args.date_format,
                           "first_is_previous_month_end": args.first_is_previous_month_end},
                "requested": {"benchmark": args.benchmark, "cpi_csv": args.cpi_csv,
                              "inflation_annual": args.inflation_annual, "rf_annual": args.rf_annual,
                              "currency": args.currency},
                "rule": {**{k: v for k, v in config.STRATEGY.items()}, "costs": config.COSTS, "bootstrap": BOOT,
                         "version": config.RULE["rule_version"]}, "loader_meta": loaded.meta}
    status, detail = "OK", None
    res = None
    try:
        if loaded.levels.empty:
            raise drill.DrillDataMissing("returns", "no usable monthly series in the file (see problems above)")
        series = csv_loader.monthly_returns(loaded.levels)
        inp = choose_inputs(args, series, snapshot())
        rets, pi, rf, report = drill.assemble(inp["universe"], inp["bench"], inp["bench_name"], inp["pi"], inp["rf"])
        settings.update({"resolved": inp["sources"] | {"benchmark_key": inp["bench_name"]}, "notes": inp["notes"],
                         "alignment": report})
        for note in inp["notes"]:
            print(f"     info: {note}")
        print(f"  benchmark: {inp['sources']['benchmark']}\n  inflation: {inp['sources']['inflation']}\n"
              f"  risk-free: {inp['sources']['risk_free']}\n  aligned months: {report['months']} "
              f"({report['first']} – {report['last']}); left out: "
              f"{ {k: len(v) for k, v in report['dropped'].items()} or 'none'}")
        res = drill.run(rets, pi, rf, inp["bench_name"], {**config.STRATEGY, "version": config.RULE["rule_version"]},
                        config.COSTS, BOOT, started.date().isoformat(), config.DRILL["min_evaluated"])
    except drill.DrillDataMissing as exc:
        status, detail = "DATA_MISSING", {"series": exc.series, "message": str(exc), "months": exc.months}
    except ValueError as exc:                     # e.g. a held series without a price in some month
        status, detail = "DATA_MISSING", {"series": "returns", "message": str(exc), "months": []}
    settings["status"], settings["detail"] = status, detail
    (out / "settings.json").write_text(json.dumps(settings, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    if status != "OK":
        print(f"\nSTATUS: DATA_MISSING — {detail['message']}")
        print(f"(problems and settings written to {out})")
        return 2

    main_path = config.EVIDENCE_DIR / "computed.json"
    main_ev = json.loads(main_path.read_text(encoding="utf-8")) if main_path.exists() else None
    payload = finite({"status": status, "plan": res["plan"], "blocks": res["blocks"], "today": res["today"],
                      "window": res["window"], "benchmark": res["benchmark"]})
    (out / "computed.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    (out / "evidence_table.md").write_text(evidence_table(res, loaded.meta, settings["resolved"], main_ev), encoding="utf-8")
    (out / "result_card_template.md").write_text(result_card_template(res, loaded.meta, args.currency, main_ev), encoding="utf-8")
    w = res["window"]
    (out / "chart.svg").write_text(chart_svg(res, f"{src.name}: growth of 100, {w['start']} – {w['end']} "
                                                  f"(same window for every line)"), encoding="utf-8")
    if not args.no_trials:
        for row in res["trials"]:
            trials.append_trial({"date": started.date().isoformat(), **row,
                                 "comment": f"{row['comment']}; drill={src.name}; sha256={loaded.meta['sha256'][:12]}; "
                                            f"benchmark={res['benchmark']}; post_freeze"},
                                path=config.DRILL["trials_path"])
    e1, e2 = res["blocks"]["E1"], res["blocks"]["E2"]
    print(f"\n  window {w['start']} – {w['end']} ({w['months']} months), same for rule and benchmark")
    print(f"  rule      vol {pct(e1['rule']['vol'])}  real CAGR {pct(e1['rule']['real_cagr'])}  "
          f"Sharpe {num(e1['rule']['sharpe'])} ± {num(e1['rule']['sharpe_se'])}  MDD {pct(e1['rule']['mdd'])}")
    print(f"  benchmark vol {pct(e1['benchmark']['vol'])}  real CAGR {pct(e1['benchmark']['real_cagr'])}  "
          f"Sharpe {num(e1['benchmark']['sharpe'])} ± {num(e1['benchmark']['sharpe_se'])}  MDD {pct(e1['benchmark']['mdd'])}")
    print(f"  Sharpe difference {num(e2.get('point'))} [{num(e2.get('lo'))}; {num(e2.get('hi'))}], zero inside: {e2.get('zero_inside')}")
    for x in res.get("warnings", []):
        print(f"  ! {x}")
    t = res["today"]
    print("  today: " + ("FEASIBLE " if t["feasible"] else "DO NOTHING ")
          + ", ".join(f"{k} {v:.1%}" for k, v in t["weights"].items() if v > 0))
    print(f"\nSTATUS: OK in {(dt.datetime.now() - started).total_seconds():.1f} s — files in {out}")
    print("  " + ("trials appended to " + config.DRILL["trials_path"].name if not args.no_trials else "trials NOT recorded (--no-trials)"))

    if args.with_tests:
        env = {**os.environ, "PFE_DRILL_SETTINGS": str((out / "settings.json").resolve())}
        print("\nRunning canary and known-answer tests on this file …", flush=True)
        return subprocess.call([sys.executable, "-m", "pytest", "-q", *TEST_FILES], cwd=config.ROOT, env=env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
