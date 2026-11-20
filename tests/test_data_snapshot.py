"""
Data layer: the app reads a fixed snapshot (no network, same numbers every time), and the only
refresh path (scripts/fetch_data.py -> refresh_raw_data) overwrites the canonical files
all-or-nothing, without adding new files. Network calls are replaced by fakes; no internet needed.
"""

import json
import shutil
from types import SimpleNamespace

import pandas as pd
import pytest
import requests

from pfe import config
from pfe.data import enpf

pytestmark = pytest.mark.skipif(not (config.RAW_DIR / enpf.CPI_FILE).exists(),
                                reason="no data snapshot in data/raw/ (run scripts/fetch_data.py)")


@pytest.fixture
def no_network(monkeypatch):
    def fail(*a, **k):
        raise AssertionError("the network must not be used here")
    monkeypatch.setattr(requests, "get", fail)
    monkeypatch.setattr(enpf.requests, "get", fail)


@pytest.fixture
def raw_copy(tmp_path, monkeypatch):
    """A private copy of data/raw/ so the refresh tests never touch the real snapshot.
    'Today' is fixed 30 days after the last ENPF value, so the freshness check does not depend
    on the day the tests run."""
    d = tmp_path / "raw"
    shutil.copytree(config.RAW_DIR, d)
    monkeypatch.setattr(enpf, "RAW_DIR", d)
    last = enpf.parse_raw_file(d / enpf.enpf_file(config.BENCHMARK)).index[-1]
    monkeypatch.setattr(enpf, "_today", lambda: last + pd.Timedelta(days=30))
    monkeypatch.setattr(enpf.time, "sleep", lambda s: None)        # no waiting in the retry loop
    return d


def _state(d):
    """Every file in the folder with its bytes — to prove that a failed refresh changed nothing."""
    return {p.name: (p.read_bytes() if p.is_file() else "<dir>") for p in d.iterdir()}


def test_snapshot_loads_without_network_and_is_deterministic(no_network):
    f1, infos1, join1 = enpf.build_monthly_dataset()
    f2, infos2, join2 = enpf.build_monthly_dataset()
    assert f1.equals(f2) and join1 == join2 and infos1 == infos2
    assert all(i["pull_date"] != "unknown" for i in infos1)


def _snapshot_responses(raw_dir):
    """Fake HTTP answers that return the current snapshot bytes, in the order of enpf._sources()."""
    return [SimpleNamespace(content=(raw_dir / s["name"]).read_bytes(), url=s["url"], headers={})
            for s in enpf._sources()]


def test_refresh_overwrites_canonical_files_without_adding_new_ones(raw_copy, monkeypatch):
    before = sorted(p.name for p in raw_copy.iterdir())
    answers = iter(_snapshot_responses(raw_copy))
    monkeypatch.setattr(enpf, "_get", lambda url, params=None: next(answers))
    written = enpf.refresh_raw_data()
    assert len(written) == len(enpf._sources())
    assert sorted(p.name for p in raw_copy.iterdir()) == before          # same files, nothing added


def test_refresh_is_all_or_nothing(raw_copy, monkeypatch):
    before = {p.name: p.read_bytes() for p in raw_copy.iterdir()}
    answers = _snapshot_responses(raw_copy)
    calls = iter(range(100))

    def flaky(url, params=None):
        i = next(calls)
        if i == 3:
            raise requests.ConnectionError("simulated failure on the 4th download")
        return answers[i]

    monkeypatch.setattr(enpf, "_get", flaky)
    with pytest.raises(requests.ConnectionError):
        enpf.refresh_raw_data()
    after = {p.name: p.read_bytes() for p in raw_copy.iterdir()}
    assert after == before                                                # unchanged, no staged leftovers


def test_refresh_rejects_a_broken_file(raw_copy, monkeypatch):
    before = {p.name: p.read_bytes() for p in raw_copy.iterdir()}
    answers = _snapshot_responses(raw_copy)
    i_cpi = [s["name"] for s in enpf._sources()].index(enpf.CPI_FILE)
    answers[i_cpi] = SimpleNamespace(content=b"<html>blocked</html>", url="x", headers={"Content-Type": "text/html"})
    it = iter(answers)
    monkeypatch.setattr(enpf, "_get", lambda url, params=None: next(it))
    with pytest.raises(ValueError):
        enpf.refresh_raw_data()
    assert {p.name: p.read_bytes() for p in raw_copy.iterdir()} == before


# ---------------------------------------------------------------------
# Review fix 2: a failure while replacing files is rolled back
# ---------------------------------------------------------------------

def test_refresh_rolls_back_when_a_file_cannot_be_replaced(raw_copy, monkeypatch):
    """Simulates a Windows lock on stat_cpi.xlsx: the ENPF files are already replaced when it fails."""
    before = _state(raw_copy)
    answers = iter(_snapshot_responses(raw_copy))
    monkeypatch.setattr(enpf, "_get", lambda url, params=None: next(answers))
    real_replace = enpf.os.replace

    def locked(src, dst):
        if str(dst).endswith(enpf.CPI_FILE) and "_backup_" not in str(src):
            raise PermissionError("file is used by another process (simulated)")
        return real_replace(src, dst)

    monkeypatch.setattr(enpf.os, "replace", locked)
    with pytest.raises(PermissionError):
        enpf.refresh_raw_data()
    assert _state(raw_copy) == before          # same bytes, no _staged_ files, no _backup_ folder


# ---------------------------------------------------------------------
# Review fix 6: wrong or truncated ENPF answers are refused
# ---------------------------------------------------------------------

def _with_enpf_answer(raw_dir, key, content: bytes):
    answers = _snapshot_responses(raw_dir)
    i = [s["name"] for s in enpf._sources()].index(enpf.enpf_file(key))
    answers[i] = SimpleNamespace(content=content, url="x", headers={})
    return iter(answers)


def test_refresh_refuses_a_truncated_enpf_series(raw_copy, monkeypatch):
    before = _state(raw_copy)
    records = json.loads((raw_copy / enpf.enpf_file("BCC")).read_text(encoding="utf-8"))
    short = json.dumps(records[:400]).encode()                 # the API lists newest first: history cut
    it = _with_enpf_answer(raw_copy, "BCC", short)
    monkeypatch.setattr(enpf, "_get", lambda url, params=None: next(it))
    with pytest.raises(ValueError, match="history now starts"):
        enpf.refresh_raw_data()
    assert _state(raw_copy) == before


def test_refresh_refuses_an_id_that_now_points_to_another_portfolio(raw_copy, monkeypatch):
    """BCC and Alatau start on the same day, so only the value comparison can tell them apart."""
    before = _state(raw_copy)
    it = _with_enpf_answer(raw_copy, "BCC", (raw_copy / enpf.enpf_file("ALATAU")).read_bytes())
    monkeypatch.setattr(enpf, "_get", lambda url, params=None: next(it))
    with pytest.raises(ValueError, match="already published values changed"):
        enpf.refresh_raw_data()
    assert _state(raw_copy) == before


def test_refresh_refuses_a_stale_enpf_series(raw_copy, monkeypatch):
    before = _state(raw_copy)
    answers = iter(_snapshot_responses(raw_copy))
    monkeypatch.setattr(enpf, "_get", lambda url, params=None: next(answers))
    monkeypatch.setattr(enpf, "_today", lambda: pd.Timestamp("2030-01-01"))
    with pytest.raises(ValueError, match="days old"):
        enpf.refresh_raw_data()
    assert _state(raw_copy) == before


@pytest.mark.parametrize("problem", ["short", "gap", "range", "no_first_of_month"])
def test_unit_value_check_rejects_bad_series(problem):
    from pfe.data.validate import DataValidationError, check_unit_values
    idx = pd.date_range("2024-01-01", periods=400, freq="D")
    s = pd.Series(1000.0, index=idx)
    if problem == "short":
        s = s.iloc[:100]
    elif problem == "gap":
        s = s.drop(idx[200:215])
    elif problem == "range":
        s.iloc[300] = 5.0
    elif problem == "no_first_of_month":
        s = s.drop(pd.Timestamp("2024-06-01"))
    with pytest.raises(DataValidationError):
        check_unit_values(s, problem)


# ---------------------------------------------------------------------
# Review fix 3: a month without a deposit rate is a gap, not a crash
# ---------------------------------------------------------------------

def test_monthly_check_allows_gaps_only_when_asked():
    from pfe.data.validate import DataValidationError, check_monthly, missing_months
    s = pd.Series([14.0, 14.1, 14.3], index=pd.PeriodIndex(["2025-01", "2025-02", "2025-04"], freq="M"))
    assert missing_months(s) == ["2025-03"]
    check_monthly(s, "deposit", 0, 40, min_rows=3, allow_gaps=True)        # no error
    with pytest.raises(DataValidationError, match="missing months"):
        check_monthly(s, "cpi", 0, 40, min_rows=3)


# ---------------------------------------------------------------------
# Review fix 4: the app's cache key changes when the snapshot changes
# ---------------------------------------------------------------------

def test_snapshot_signature_changes_when_a_file_is_replaced(raw_copy):
    before = enpf.snapshot_signature()
    assert before == enpf.snapshot_signature()                              # stable while nothing changes
    meta = raw_copy / "stat_cpi.meta.json"
    meta.write_text(meta.read_text(encoding="utf-8") + " ", encoding="utf-8")
    assert enpf.snapshot_signature() != before
