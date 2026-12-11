"""
Forward ledger (pfe.core.ledger, scripts/forward_ledger.py): the row states exactly what the frozen rule says.
SYNTHETIC data, plus one check on the real snapshot (marked).
"""

import csv
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pfe import config
from pfe.core import ledger, strategy as st, views

ROOT = Path(__file__).resolve().parents[1]
CFG = {**config.STRATEGY, "version": "test", "first_decision": "2020-12"}
IDX = pd.period_range("2019-01", periods=50, freq="M")          # last month 2023-02


def returns(seed=3):
    rng = np.random.default_rng(seed)
    return pd.DataFrame({"NBRK": rng.normal(0.008, 0.004, len(IDX)), "A": rng.normal(0.012, 0.02, len(IDX)),
                         "B": rng.normal(0.014, 0.03, len(IDX))}, index=IDX)


PI = pd.Series(0.004, index=IDX)
needs_data = pytest.mark.skipif(not (config.RAW_DIR / "nbk_base_rate.json").exists(), reason="no data snapshot")


def parse(text: str) -> dict:
    text = text.replace("DO_NOTHING ", "")
    return {k: float(v) for k, v in (x.split("=") for x in text.split(";"))}


def script():
    spec = importlib.util.spec_from_file_location("forward_ledger", ROOT / "scripts" / "forward_ledger.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_header_starts_with_the_final_brief_columns():
    assert ledger.HEADER[:5] == ["date", "data_through", "signal", "position", "commit_hash"]


def test_signal_is_the_rule_today_and_position_the_last_annual_decision():
    rets = returns()
    row = ledger.entry(rets, PI, "NBRK", CFG, "2026-12-11", "abc")
    today = views.strategy_today(rets, PI, "NBRK", list(rets.columns), CFG, 1.0)
    assert parse(row["signal"]) == pytest.approx({k: v for k, v in today["weights"].items() if v > 1e-12}, abs=1e-4)
    assert row["data_through"] == "2023-02"
    # decisions 2020-12, 2021-12, 2022-12 are in force by 2023-02 -> the last is 2022-12, effective 2023-01
    t = pd.Period("2022-12", "M")
    d = st.target_weights(rets.loc[rets.index <= t].tail(CFG["lookback"]), PI, "constrained",
                          CFG["covariance"], CFG["real_floor"])
    expected = d["weights"] if d["feasible"] else {"NBRK": 1.0}
    assert parse(row["position"]) == pytest.approx({k: v for k, v in expected.items() if v > 1e-12}, abs=1e-4)
    assert row["position_since"] == "2023-01" and row["next_decision"] == "2023-12"
    assert sum(parse(row["signal"]).values()) == pytest.approx(1.0, abs=1e-3)


def test_do_nothing_is_written_as_such():
    rets = returns()
    rets[:] = -0.01
    row = ledger.entry(rets, PI, "NBRK", CFG, "2026-12-11", "abc")
    assert row["status"] == "DO_NOTHING" and row["signal"] == "DO_NOTHING NBRK=1.0000"
    assert row["position"] == "NBRK=1.0000"


def test_the_row_does_not_depend_on_months_after_data_through():
    rets = returns()
    a = ledger.entry(rets.iloc[:40], PI, "NBRK", CFG, "d", "c")
    b = ledger.entry(rets.iloc[:40].copy(), PI, "NBRK", CFG, "d", "c")
    noisy = rets.copy()
    noisy.iloc[40:] = 0.5
    c = ledger.entry(noisy.iloc[:40], PI, "NBRK", CFG, "d", "c")
    assert a == b == c


def test_append_only_once_per_data_month(tmp_path):
    mod = script()
    path = tmp_path / "forward_ledger.csv"
    row = ledger.entry(returns(), PI, "NBRK", CFG, "2026-12-11", "abc")
    assert mod.append_row(row, path) is True
    assert mod.append_row({**row, "date": "2026-12-12"}, path) is False
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1 and list(rows[0]) == ledger.HEADER


@needs_data
def test_real_snapshot_row_matches_the_strategy_screen():
    """REAL snapshot: the ledger signal is the decision shown on the Strategy page (same core function)."""
    from pfe.data import enpf, rulelab
    frame, *_ = enpf.build_monthly_dataset()
    rets, pi, _rf, bench = rulelab.strategy_data(frame)
    cfg = rulelab.strategy_cfg()
    row = ledger.entry(rets, pi, bench, cfg, "2026-12-11", "abc")
    today = views.strategy_today(rets, pi, bench, list(rets.columns), cfg, 1.0)
    assert row["data_through"] == today["as_of"]
    assert parse(row["signal"]) == pytest.approx({k: v for k, v in today["weights"].items() if v > 1e-12}, abs=1e-4)
