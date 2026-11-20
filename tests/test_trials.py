"""Trial ledger: header matches brief §8.2, lines are appended, bad rows are refused."""

import pytest

from pfe.data.trials import HEADER, append_trial, load_trials


def _row(**kw):
    row = dict.fromkeys(HEADER, "")
    row.update({"sample": "train", **kw})
    return row


def test_header_matches_brief():
    assert HEADER == ["date", "config_id", "rule_version", "param", "window_start", "window_end",
                      "sharpe", "cagr", "mdd", "sample", "comment"]


def test_append_keeps_old_lines(tmp_path):
    path = tmp_path / "trials.csv"
    append_trial(_row(config_id="a"), path)
    append_trial(_row(config_id="b"), path)
    assert list(load_trials(path)["config_id"]) == ["a", "b"]


def test_bad_sample_refused(tmp_path):
    with pytest.raises(ValueError):
        append_trial(_row(sample="oops"), tmp_path / "trials.csv")
