"""Product v3 §8.1 — eligibility engine: who can transfer where, from the registry only."""

import pytest

from pfe.core.eligibility import eligibility, eligibility_all
from pfe.data import registry

REG = registry.load_registry()
E = {e["data_key"]: e for e in REG["entities"]}
TODAY = "2026-11-20"


def status(key, age, sex="male", on=TODAY):
    return eligibility(E[key], age, sex, on)["status"]


@pytest.mark.parametrize("age,sex,expected", [
    (30, "male", "available"),
    (59, "male", "available"),
    (59, "female", "unavailable_age"),
    (60, "male", "unavailable_age"),
    (58, "female", "unavailable_age"),
    (57, "female", "available"),
    (59, "unspecified", "depends_on_sex"),
    (58, "unspecified", "depends_on_sex"),
    (57, "unspecified", "available"),
    (80, "male", "unavailable_age"),
    (80, "female", "unavailable_age"),
    (80, "unspecified", "unavailable_age"),
])
def test_alatau_age_limits_60_men_58_women(age, sex, expected):
    assert status("ALATAU", age, sex) == expected


def test_tansar_has_the_same_age_limits_as_alatau():
    # Team statement 2026-11-20 (registry): same limits as Alatau City Invest
    for age in range(18, 101):
        for sex in ("male", "female", "unspecified"):
            assert status("TANSAR", age, sex) == status("ALATAU", age, sex), (age, sex)


def test_hgm_closed_since_2026_01_01():
    assert status("HGM", 30, on="2026-11-20") == "closed_to_new_transfers"
    assert status("HGM", 30, on="2026-01-01") == "closed_to_new_transfers"
    assert status("HGM", 30, on="2025-12-31") == "available"


def test_enpf_always_available():
    for age in (None, 18, 59, 80, 100):
        for sex in ("male", "female", "unspecified"):
            r = eligibility(E["NBRK"], age, sex, TODAY)
            assert r["status"] == "available" and r["allocatable"]


def test_age_not_entered_yet():
    assert status("ALATAU", None) == "age_unknown"
    assert status("BCC", None) == "available"            # no age rule in the register
    assert status("HGM", None) == "closed_to_new_transfers"


def test_reason_is_filled_from_the_registry_values():
    r = eligibility(E["ALATAU"], 65, "male", TODAY)
    lim = E["ALATAU"]["age_limits"]
    assert r["params"] == {"male": lim["male_max_age_exclusive"], "female": lim["female_max_age_exclusive"]}
    assert "60" in r["reason"] and "58" in r["reason"]
    assert r["source"] == lim["source"] and r["verified"] is False
    closed = eligibility(E["HGM"], 30, "male", TODAY)
    assert closed["reason"] == E["HGM"]["status_note"].strip() and not closed["allocatable"]


def test_unknown_restriction_and_no_data():
    todo = {**E["BCC"], "age_limits": "TODO"}
    assert eligibility(todo, 30, "male", TODAY)["status"] == "unknown_restriction"
    assert eligibility(E["BCC"], 30, "male", TODAY, has_data=False)["status"] == "no_data"


def test_80_year_old_sees_the_right_picture():
    """The team's own scenario (05 §3.3)."""
    keys = {e["data_key"] for e in REG["entities"]}
    res = eligibility_all(REG["entities"], 80, "unspecified", TODAY, keys)
    st = {k: v["status"] for k, v in res["statuses"].items()}
    assert st["NBRK"] == "available"
    assert st["ALATAU"] == st["TANSAR"] == "unavailable_age"
    assert st["HGM"] == "closed_to_new_transfers"
    assert all(st[k] == "available" for k in ("BCC", "CENTRAS", "HF"))
    s = res["summary"]
    assert (s["managers"], s["available"], s["unavailable_age"], s["closed"]) == (6, 3, 2, 1)


def test_bad_inputs_are_rejected():
    with pytest.raises(ValueError):
        eligibility(E["BCC"], 30, "x", TODAY)
    with pytest.raises(ValueError):
        eligibility(E["BCC"], -1, "male", TODAY)
