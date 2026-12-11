"""
Every number in the dossier comes from a file, never from typing (Final D3: "final numbers, same window everywhere").

  python scripts/dossier_numbers.py            # check: exit 1 if a generated block differs from evidence/
  python scripts/dossier_numbers.py --write    # refill the blocks in docs/dossier/DOSSIER.md and RESULT_CARD.md

A block is the text between  <!-- BEGIN generated:NAME -->  and  <!-- END generated:NAME -->. Everything outside the
blocks (the team's words: D1, D5, verdicts) is never touched. Sources: evidence/computed.json, evidence/e6.csv,
evidence/e7.csv, trials.csv, annex/bootstrap_sensitivity.csv, forward_ledger.csv, config.py.
"""

import argparse
import ast
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pfe import config  # noqa: E402

DOSSIER = config.ROOT / "docs" / "dossier" / "DOSSIER.md"
RESULT_CARD = config.ROOT / "RESULT_CARD.md"
FILES = [DOSSIER, RESULT_CARD]
BLOCK = re.compile(r"(<!-- BEGIN generated:(?P<name>[\w-]+) -->\n)(?P<body>.*?)(<!-- END generated:(?P=name) -->)", re.S)


def pct(x, d=2):
    return "—" if x is None else f"{x:.{d}%}"


def num(x, d=2):
    return "—" if x is None else f"{x:.{d}f}"


def rows_csv(path: Path) -> list:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def blocks() -> dict:
    c = json.loads((config.EVIDENCE_DIR / "computed.json").read_text(encoding="utf-8"))
    e1, e2, e3, e4, e5, e8 = (c[k] for k in ("E1", "E2", "E3", "E4", "E5", "E8"))
    w = e1["window"]
    out = {}

    def row(name, x):
        return (f"| {name} | {pct(x['vol'])} | {pct(x['real_cagr'])} | {pct(x['cagr'])} | {pct(x['mdd'])} | "
                f"{num(x['sharpe'])} ± {num(x['sharpe_se'])} | {pct(x.get('share_private'), 1)} | {x.get('transfers', '—')} |")
    dec = e1.get("decisions") or []
    out["window"] = (f"Evaluation window: **{w['start']} – {w['end']} ({w['months']} months)**, the same for the rule, "
                     f"every benchmark and every block below. Test period opened: "
                     f"**{', '.join(config.TEST_OPENED) if config.TEST_OPENED else 'not yet (closed)'}**.")
    out["e1"] = "\n".join([
        "| Portfolio | Volatility (headline) | Real CAGR | CAGR | Max drawdown | Sharpe ± SE | Share outside NBK | Transfers |",
        "|---|---|---|---|---|---|---|---|",
        row("Rule B1 (frozen)", e1["rule"]), row("100% ENPF/NBK", e1["benchmark"]),
        row("Equal weight", e1["others"]["equal"]), row("Minimum variance (GMV)", e1["others"]["gmv"]), "",
        f"R8: volatility below the benchmark — {e1['objectives']['vol_below_benchmark']}; real CAGR ≥ 0 — "
        f"{e1['objectives']['real_cagr_nonnegative']}. Decisions: "
        + "; ".join(f"{d['decision']} → {'feasible' if d['feasible'] else 'Do Nothing'}" for d in dec) + "."])
    out["e2"] = (f"Sharpe difference (rule − benchmark) {num(e2['point'])}, {int(e2['level'] * 100)}% paired circular block "
                 f"bootstrap interval [{num(e2['lo'])}; {num(e2['hi'])}] (block {e2['block']}, {e2['draws']} draws, "
                 f"seed {config.BOOTSTRAP_SEED}, {e2['months']} months); p = {num(e2['p_value'])}; zero inside: {e2['zero_inside']}.")
    out["e3"] = "\n".join(["| Cost per unit of one-way turnover | Volatility | Real CAGR | Sharpe | CAGR advantage |",
                           "|---|---|---|---|---|"]
                          + [f"| {pct(x['c'], 1)} | {pct(x['vol'])} | {pct(x['real_cagr'])} | {num(x['sharpe'])} | "
                             f"{pct(x['advantage_cagr'])} |" for x in e3["levels"]]
                          + ["", f"Break-even cost: {pct(e3['break_even_cost'])}."])
    out["e4"] = "\n".join(["| Window | Months | Vol rule | Vol benchmark | Sharpe difference |", "|---|---|---|---|---|"]
                          + [f"| {x['window']} ({x['start']} – {x['end']}) | {x['months']} | {pct(x['vol'])} | "
                             f"{pct(x['vol_benchmark'])} | {num(x['sharpe_diff'])} |" for x in e4["windows"]])
    out["e5"] = "\n".join(["| Variant | Volatility | Real CAGR | Sharpe | Transfers |", "|---|---|---|---|---|"]
                          + [f"| {k} | {pct(v['vol'])} | {pct(v['real_cagr'])} | {num(v['sharpe'])} | {v['transfers']} |"
                             for k, v in e5["variants"].items()]
                          + ["", f"Spread of Sharpe across look-backs: {num(e5['spread'])}."])
    e6 = rows_csv(config.EVIDENCE_DIR / "e6.csv")
    if e6:
        r = {k: ast.literal_eval(v) for k, v in e6[0].items()}
        span = lambda k: " – ".join(r[k])                                            # noqa: E731
        out["e6"] = (f"Warm-up {span('windows.warmup')}, train {span('windows.train')}, validation "
                     f"{span('windows.validation')}, test {span('windows.test')}; test opened: "
                     f"{', '.join(r['test_opened']) if r['test_opened'] else 'not yet (closed)'}.")
    e7 = rows_csv(config.EVIDENCE_DIR / "e7.csv")
    n_trials = len(rows_csv(config.TRIALS_PATH))
    n_drill = len(rows_csv(config.DRILL["trials_path"]))
    tr = rows_csv(config.TRIALS_PATH)
    configs = sorted({r["config_id"] for r in tr})
    dates = sorted({r["date"] for r in tr})
    samples = sorted({r["sample"] for r in tr})
    line = (f"trials.csv: {n_trials} rows = {len(configs)} configurations ({', '.join(configs)}) × samples "
            f"({', '.join(samples)}), logged on {', '.join(dates)}; trials_drill.csv (post-freeze drill runs): {n_drill} rows.")
    if e7:
        x = e7[0]
        std = float(x["sharpe_std"]) if x["sharpe_std"] else None
        line += (f" In-sample (train) Sharpe over {x['train_trials']} rows: best {num(float(x['best_sharpe']))}, median "
                 f"{num(float(x['median_sharpe']))}, spread (SD) {num(std)}; Sharpe expected from the best of that many "
                 f"noise rules: {num(float(x['expected_best_noise_sharpe']))}"
                 + (" — every configuration gave the same train result (Do Nothing at both train decisions), so "
                    "there was nothing to pick between and no selection bias to correct." if std == 0 else "."))
    out["e7"] = line
    out["e8"] = "\n".join([f"Historical {int(e8['level'] * 100)}% VaR and worst month, {e8['window']['start']} – {e8['window']['end']}:",
                           "", "| | Worst month | VaR |", "|---|---|---|",
                           f"| Rule | {pct(e8['rule']['worst_month'])} | {pct(e8['rule']['var'])} |",
                           f"| 100% ENPF/NBK | {pct(e8['benchmark']['worst_month'])} | {pct(e8['benchmark']['var'])} |"])
    sens = rows_csv(config.ROOT / "annex" / "bootstrap_sensitivity.csv")
    if sens:
        blocks_ = sorted({int(r["block"]) for r in sens})
        managers = list(dict.fromkeys(r["manager"] for r in sens))
        get = {(r["manager"], int(r["block"])): r for r in sens}
        out["sensitivity"] = "\n".join(
            [f"M² vs ENPF/NBK, window {sens[0]['window_start']} – {sens[0]['window_end']}: p after Holm by block length (months).",
             "", "| Manager | M² | " + " | ".join(f"block {b}" for b in blocks_) + " |", "|---|---|" + "---|" * len(blocks_)]
            + [f"| {m} | {pct(float(get[(m, blocks_[0])]['m2']))} | "
               + " | ".join(num(float(get[(m, b)]["p_holm"])) for b in blocks_) + " |" for m in managers])
    cost = e3["levels"][-1]
    win4 = {x["window"]: x for x in e4["windows"]}
    test = win4.get("test")
    out["rc-numbers"] = "\n".join([
        f"Rule: B1 (frozen, tag freeze-w13) on ENPF/NBK and the open private managers, {w['start']}–{w['end']}, monthly "
        f"({w['months']} months; test period {config.WINDOWS['test'][0]}–{config.WINDOWS['test'][1]} opened "
        f"{', '.join(config.TEST_OPENED) or 'not yet'}).",
        f"Result: the rule earned {pct(e1['rule']['cagr'])} a year ({pct(e1['rule']['real_cagr'])} after inflation) against "
        f"{pct(e1['benchmark']['cagr'])} ({pct(e1['benchmark']['real_cagr'])}) for 100% ENPF/NBK, with volatility "
        f"{pct(e1['rule']['vol'])} against {pct(e1['benchmark']['vol'])}; maximum drawdown {pct(e1['rule']['mdd'])} against "
        f"{pct(e1['benchmark']['mdd'])}; net of costs of {pct(cost['c'], 1)} per unit of turnover the advantage is "
        f"{pct(cost['advantage_cagr'])} a year; break-even cost {pct(e3['break_even_cost'])}.",
        f"Sharpe difference {num(e2['point'])}, {int(e2['level'] * 100)}% interval [{num(e2['lo'])}, {num(e2['hi'])}], "
        f"zero inside: {e2['zero_inside']}."
        + (f" Test window alone: volatility {pct(test['vol'])} against {pct(test['vol_benchmark'])}, Sharpe difference "
           f"{num(test['sharpe_diff'])}." if test else "")])
    out["d1-table"] = "\n".join([
        f"Same months for both: {w['start']} – {w['end']}.", "",
        "| What it measures (plain words) | Rule B1 | Stay 100% in ENPF/NBK |", "|---|---|---|",
        f"| How much the savings swing up and down in a typical year (volatility) | {pct(e1['rule']['vol'])} | {pct(e1['benchmark']['vol'])} |",
        f"| Growth a year after inflation (real CAGR) | {pct(e1['rule']['real_cagr'])} | {pct(e1['benchmark']['real_cagr'])} |",
        f"| Worst fall from a previous high (max drawdown) | {pct(e1['rule']['mdd'])} | {pct(e1['benchmark']['mdd'])} |",
        f"| Extra growth a year after transfer costs of {pct(cost['c'], 1)} | {pct(cost['advantage_cagr'])} | — |",
        f"| Could the difference be luck? (90% interval of the Sharpe difference contains 0) | "
        f"{'yes' if e2['zero_inside'] else 'no'} | — |"])
    ledger = rows_csv(config.FORWARD_LEDGER_PATH)
    out["ledger"] = (f"forward_ledger.csv: {len(ledger)} row{'' if len(ledger) == 1 else 's'}, last data through {ledger[-1]['data_through']} "
                     f"(signal {ledger[-1]['signal']})." if ledger else "forward_ledger.csv: not started yet.")
    return out


def render(text: str, values: dict) -> tuple[str, list]:
    missing = []

    def fill(m):
        name = m.group("name")
        if name not in values:
            missing.append(name)
            return m.group(0)
        return f"{m.group(1)}{values[name]}\n{m.group(4)}"
    return BLOCK.sub(fill, text), missing


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--write", action="store_true")
    p.add_argument("--path", action="append", help="file(s) to check or fill (default: DOSSIER.md and RESULT_CARD.md)")
    args = p.parse_args(argv)
    values, status = blocks(), 0
    for path in [Path(x) for x in args.path] if args.path else FILES:
        text = path.read_text(encoding="utf-8")
        new, missing = render(text, values)
        if missing:
            print(f"{path.name}: no source for block(s): {missing}")
            status = 1
        if args.write:
            path.write_text(new, encoding="utf-8")
            print(f"{path.name}: {len(BLOCK.findall(new))} generated blocks refilled")
        elif new != text:
            print(f"{path.name}: generated numbers differ from evidence/ — run with --write (or regenerate evidence first)")
            status = 1
        else:
            print(f"{path.name}: every generated block matches evidence/")
    return status

if __name__ == "__main__":
    raise SystemExit(main())
