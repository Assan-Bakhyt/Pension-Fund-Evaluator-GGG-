"""Product v3 §8.2, §8.6, §8.7 — registry integrity, no hard-coded managers/colours in the UI,
common window = intersection of the selected series, no minimum-sufficiency threshold logic."""

import copy
import re

import pandas as pd
import pytest

from pfe import config
from pfe.core import views
from pfe.data import registry
from pfe.data.validate import DataValidationError

REG = registry.load_registry()
RULES = registry.load_rules()
UI = sorted((config.ROOT / "frontend" / "src").rglob("*.ts*"))


def test_registry_ids_and_colours_are_unique_and_valid():
    ents = REG["entities"]
    assert len({e["id"] for e in ents}) == len(ents)
    assert len({e["data_key"] for e in ents}) == len(ents)
    for key, scen in (("colour", "scenario_colour"), ("colour_dark", "scenario_colour_dark")):
        cols = [e[key].upper() for e in ents] + [REG[scen].upper()]
        assert len(set(cols)) == len(cols)
        assert all(re.fullmatch(r"#[0-9A-F]{6}", c) for c in cols)
    assert sum(e["kind"] == "benchmark" for e in ents) == 1
    assert registry.benchmark_key() == config.BENCHMARK


def test_every_legal_fact_has_a_source_and_as_of():
    for f in RULES["facts"]:
        assert f["source"] and f["as_of"] and "verified" in f, f["id"]
    for e in REG["entities"]:
        if e["transfer_status"] == "closed_to_new_transfers":
            assert e["source"] and e["status_since"] and e["status_note"]
        if isinstance(e.get("age_limits"), dict):
            assert e["age_limits"]["source"] and e["age_limits"]["as_of"]


@pytest.mark.parametrize("breakage", [
    lambda r: r["entities"][1].update(colour=r["entities"][2]["colour"]),
    lambda r: r["entities"][1].update(colour="blue"),
    lambda r: r["entities"][1].update(id=r["entities"][2]["id"]),
    lambda r: r["entities"][1].pop("display_name"),
    lambda r: r["entities"][1].update(transfer_status="maybe"),
    lambda r: r["entities"][2].update(age_limits={"male_max_age_exclusive": 60}),
])
def test_a_broken_registry_is_refused(breakage):
    bad = copy.deepcopy(REG)
    breakage(bad)
    with pytest.raises(DataValidationError):
        registry.validate_registry(bad)


def test_ui_has_no_manager_name_or_registry_colour_literal():
    """Names and colours live only in config/ipm_registry.yaml (05 §1, §2.1)."""
    names = [e["display_name"] for e in REG["entities"] if e["kind"] == "ipm"]
    colours = [e[k].lower() for e in REG["entities"] for k in ("colour", "colour_dark")]
    colours += [REG["scenario_colour"].lower(), REG["scenario_colour_dark"].lower()]
    assert UI, "frontend/src not found"
    for path in UI:
        text = path.read_text(encoding="utf-8")
        for n in names:
            assert n not in text, f"{path.name} contains the manager name {n!r}"
        low = text.lower()
        for c in colours:
            assert c not in low, f"{path.name} contains the registry colour {c}"


def test_no_minimum_sufficiency_threshold_anywhere():
    """05 §2.2, §8.7: the threshold no longer limits transfers — no logic, input or caption."""
    pat = re.compile(r"sufficien|threshold|достаточност|жеткіліктілік", re.I)
    code = list((config.ROOT / "src").rglob("*.py")) + [config.ROOT / "app.py"] + UI
    for path in code:
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if pat.search(line) and "no minimum-sufficiency" not in line.lower() and "never checked" not in line.lower():
                pytest.fail(f"{path.name}:{i}: {line.strip()}")


# --- common window (05 §8.6) ---

def _rets(spec: dict) -> dict:
    """{key: (first, last)} -> monthly return series of zeros on those months."""
    out = {}
    for k, (a, b) in spec.items():
        idx = pd.period_range(a, b, freq="M")
        out[k] = pd.Series(0.0, index=idx)
    return out


def test_common_window_is_the_intersection_of_the_selected_series():
    rets = _rets({"B": ("2020-01", "2026-09"), "rf": ("2019-01", "2026-09"), "pi": ("2019-01", "2026-08"),
                  "X": ("2021-04", "2026-09"), "Y": ("2023-01", "2026-09")})
    w = views.common_window(rets, ["B", "X", "Y"], "B", None)
    assert (str(w["start"]), str(w["end"]), w["months"], w["limited_by"]) == ("2023-01", "2026-08", 44, "Y")
    w = views.common_window(rets, ["B", "X"], "B", None)
    assert (str(w["start"]), w["limited_by"]) == ("2021-04", "X")
    w = views.common_window(rets, ["B", "X"], "B", 12)                # the preset is shorter: nothing limits it
    assert (str(w["start"]), str(w["end"]), w["months"], w["limited_by"]) == ("2025-09", "2026-08", 12, None)
    w = views.common_window(rets, ["B"], "B", None)
    assert str(w["start"]) == "2020-01" and w["limited_by"] is None


def test_common_window_without_a_shared_month_is_refused():
    rets = _rets({"B": ("2020-01", "2020-12"), "rf": ("2020-01", "2026-09"), "pi": ("2020-01", "2026-09"),
                  "X": ("2022-01", "2022-12")})
    with pytest.raises(ValueError):
        views.common_window(rets, ["B", "X"], "B", None)


def test_a_missing_logo_file_is_refused():
    reg = copy.deepcopy(registry.load_registry())
    reg["entities"][0]["logo"] = "logos/does-not-exist.png"
    with pytest.raises(DataValidationError):
        registry.validate_registry(reg)
