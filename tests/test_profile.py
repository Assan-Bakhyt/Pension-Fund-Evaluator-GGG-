"""Personalized Strategy (pfe.core.profile, DECISIONS #58): the brief's control examples (part 4.4), the glide path,
the edge cases of HCR, the grids, the recovery filter, the tie-break, the decision table, and the API mode
objective = "personal" on the snapshot (the decisions recorded on today's data)."""

from itertools import product

import numpy as np
import pandas as pd
import pytest

from pfe import config
from pfe.core import advisor as A
from pfe.core import profile as P

PARAMS = {"real_rate": 0.03, "income_haircut": 0.70, "rc_floor": 0.2, "rc_slope": 0.8,
          "glide_nodes": [[3, 0.0], [5, 0.30], [10, 0.55], [13, 0.80], [20, 0.90], [30, 1.00]],
          "hcr_keep": 0.10, "h_keep": 5, "private_cap": 0.40, "benchmark_margin": 0.0,
          "auto_return_buffer_months": 0.5, "real_filter_min_months": 13}

# Brief part 4.4, "Контрольные примеры": S, monthly C, H, RT -> PV_C, HCR, RC, c(H), s, binding term
CONTROL = [
    (150_000, 40_000, 42, 1.0, 7_963_657, 0.982, 0.985, 1.00, 0.985, ["rc"]),
    (3_000_000, 40_000, 23, 0.5, 5_525_052, 0.648, 0.718, 0.930, 0.500, ["rt"]),
    (6_000_000, 50_000, 11, 0.5, 3_886_102, 0.393, 0.514, 0.633, 0.500, ["rt"]),
    (200_000, 30_000, 5, 0.5, 1_154_086, 0.852, 0.882, 0.300, 0.300, ["glide"]),
    (15_000_000, 40_000, 5, 1.0, 1_538_782, 0.093, 0.274, 0.300, 0.274, ["rc"]),
]


@pytest.mark.parametrize("S, C, H, rt, pv, hcr, rc, c, s, binding", CONTROL)
def test_control_examples_of_the_brief(S, C, H, rt, pv, hcr, rc, c, s, binding):
    r = P.risk_profile(S, C, H, [rt] * 3, PARAMS)
    assert round(r["pv_c"]) == pv
    assert round(r["hcr"], 3) == hcr and round(r["rc"], 3) == rc
    assert round(r["glide"], 3) == pytest.approx(c) and round(r["s"], 3) == pytest.approx(s)
    assert r["limited_by"] == binding


def test_glide_path_nodes_and_interpolation():
    g = lambda h: P.glide(h, PARAMS["glide_nodes"])  # noqa: E731
    assert [g(h) for h in (0, 3, 5, 10, 13, 20, 30, 45)] == pytest.approx([0, 0, 0.3, 0.55, 0.8, 0.9, 1, 1])
    assert g(4) == pytest.approx(0.15) and g(11) == pytest.approx(0.55 + 0.25 / 3)


def test_human_capital_edge_cases():
    assert P.human_capital(1_000, 100, 0, 0.03, 0.7)["status"] == "PAYOUT"
    assert P.human_capital(1_000, 0, 10, 0.03, 0.7)["hcr"] == 0                 # nothing more will come in
    assert P.human_capital(0, 100, 10, 0.03, 0.7)["hcr"] == 1                   # nothing saved yet
    assert P.human_capital(0, 0, 10, 0.03, 0.7)["status"] == "DATA_MISSING"
    with pytest.raises(ValueError):
        P.human_capital(-1, 100, 10, 0.03, 0.7)
    # r = 0: the annuity factor is H itself
    assert P.human_capital(0, 100, 10, 0.0, 0.5)["pv_c"] == pytest.approx(0.5 * 1200 * 10)


def test_risk_tolerance_scores():
    assert P.risk_tolerance([0, 0.5, 1]) == 0.5
    assert P.risk_tolerance(None) is None and P.risk_tolerance([1, None, 1]) is None
    with pytest.raises(ValueError):
        P.risk_tolerance([0.3, 1, 1])


def test_contributions_salary_cap_and_not_working():
    c = P.contribution_summary("salary", 500_000, True, 425_000, False, 0.10)
    assert c["monthly"] == 50_000 and c["annual"] == 600_000 and not c["capped"] and c["real_growth"] == 0
    capped = P.contribution_summary("salary", 9_000_000, True, 425_000, False, 0.10)
    assert capped["monthly"] == 425_000 and capped["capped"]             # model assumption: warning, not refusal
    with pytest.raises(ValueError):
        P.contribution_summary("opv", 500_000, True, 425_000, True, 0.10)  # verified cap: refused (API 422)
    assert P.contribution_summary("opv", 40_000, False, 425_000, False, 0.10)["monthly"] == 0


def test_sex_not_given_uses_the_smaller_horizon():
    rule = {"male": 63, "female": 61}
    assert P.years_to_retirement(40, "male", rule)["years"] == 23
    r = P.years_to_retirement(40, "unspecified", rule)
    assert r["years"] == 21 and r["retire_age"] == 61 and r["sex_assumed"]


def test_base_grid_cap_and_closed_managers():
    full = [w for w in product(range(21), repeat=5) if sum(w) == 20 and max(w[1:]) <= 8]
    assert len(P.base_grid([True] * 4, 0.40)) == len(full) == 5256
    g = P.base_grid([True, True, True, False], 0.40)                  # ALATAU closed for this client
    assert (g[:, 4] == 0).all() and (g[:, 1:] <= 0.4 + 1e-12).all()
    assert np.allclose(g.sum(axis=1), 1) and [1, 0, 0, 0, 0] in g.tolist()


def test_selection_grid_manual_share():
    g, why = P.selection_grid([True] * 4, 0.40, 25)
    assert why is None and np.allclose(g[:, 0], 0.25) and (g[:, 1:] <= 0.4 + 1e-12).all()
    assert P.selection_grid([True] * 4, 0.40, 100)[0].tolist() == [[1, 0, 0, 0, 0]]
    assert P.selection_grid([False] * 4, 0.40, 50)[1] == "no_manager"
    # two managers at most 40% each cannot hold 100%: no portfolio at a = 0
    assert P.selection_grid([True, True, False, False], 0.40, 0)[1] == "private_cap"


def test_drawdown_months_known_answer():
    # V = 100, 90, 94.5, 100.17 (peak regained after 3 months), 99.17 (open drawdown, 1 month)
    done, cur, depth = P.drawdown_months(np.array([[-0.1], [0.05], [0.06], [-0.01]]))
    assert done.tolist() == [3] and cur.tolist() == [1] and depth[0] == pytest.approx(-0.1)
    done, cur, _ = P.drawdown_months(np.array([[0.01], [0.02]]))
    assert done.tolist() == [0] and cur.tolist() == [0]


def test_recovery_uses_the_common_history_of_held_funds():
    months = pd.period_range("2020-01", periods=12, freq="M")
    rets = pd.DataFrame(0.01, index=months, columns=list(A.FUNDS))
    rets.loc[:"2020-05", "HF"] = np.nan                      # HF starts later
    rets.loc["2020-02", "NBRK"] = -0.05                      # NBK drawdown before HF exists
    w = np.array([[1, 0, 0, 0, 0], [0.5, 0.5, 0, 0, 0]], dtype=float)
    rec = P.recovery(w, rets, months_available=4)
    assert rec["months"].tolist() == [12, 7]                 # the mix only 2020-06 – 2020-12
    assert rec["observed"][1] == 0 and rec["pass"][1]
    assert rec["observed"][0] >= 4 and not rec["pass"][0]     # 2020-02 drop needs 5 months at 1%


def test_tie_break_lower_volatility_then_stress_then_hhi():
    st = {"mu": np.array([0.01, 0.01, 0.01, 0.009]), "sigma": np.array([0.03, 0.02, 0.02, 0.01]),
          "worst": np.array([-0.05, -0.04, -0.04, -0.01]), "hhi": np.array([0.3, 0.5, 0.4, 0.2])}
    assert P._best(st, np.ones(4, dtype=bool)) == 2
    assert P._best(st, np.array([True, False, False, True])) == 0
    assert P._best(st, np.zeros(4, dtype=bool)) is None


def _prof(hcr):
    return {"hcr": hcr}


def test_decision_table_rules_4_to_9():
    ok = {f: {"pass": True} for f in P.FILTERS}
    bad = {**ok, "real_floor": {"pass": False}}
    assert P.decide(_prof(0.09), 5, PARAMS, True, ok, 0.01, False, ())[:2] == (4, "KEEP_ENPF")
    assert P.decide(_prof(0.09), 6, PARAMS, True, ok, 0.0, False, ())[:2] == (6, "KEEP_ENPF")
    assert P.decide(_prof(0.85), 5, PARAMS, False, bad, -0.01, False, ()) == (7, "TRANSFER_CAUTION",
                                                                             ["nbrk_failed:real_floor"])
    assert P.decide(_prof(0.5), 20, PARAMS, True, ok, 0.01, True, ("x",)) == (8, "TRANSFER_CAUTION",
                                                                           ["open_drawdown", "unverified:x"])
    assert P.decide(_prof(0.5), 20, PARAMS, True, ok, 0.01, False, ()) == (9, "TRANSFER", [])


# ---------------------------------------------------------------------------- the whole mode on synthetic data

MU = np.array([0.082, 0.111, 0.154, 0.109, 0.108])
SIG = np.array([0.0494, 0.0343, 0.0379, 0.0290, 0.0424])
COV = 0.35 * np.outer(SIG, SIG)
np.fill_diagonal(COV, SIG ** 2)
EST = (MU, COV, (1 + MU) ** (1 / 12) - 1, MU / 12 - 0.005, 0.0)     # every real mean > 0: NBK passes
USD = np.array([0.41, 0.40, 0.25, 0.35, 0.32])
DEMO = {"private_down": [-0.02, -0.08, -0.15, -0.06, -0.10], "nbrk_down": [-0.10, -0.04, -0.05, -0.03, -0.05],
        "market_crisis": [-0.08, -0.12, -0.15, -0.09, -0.12]}
SHOCKS = A.shock_matrix(DEMO, USD, -0.2)
RETS = pd.DataFrame(0.005, index=pd.period_range("2021-01", periods=48, freq="M"), columns=list(A.FUNDS))


def run(S, C, H, rt, limit=None, nbrk=None, current=None, allowed=(True,) * 4, unverified=()):
    contrib = P.contribution_summary("opv", C, True, None, False, 0.10)
    inp = P.inputs(savings=S, contribution=contrib, years=H, months_left=12 * H, answers=[rt] * 3, limit=limit,
                   nbrk=nbrk, current=current)
    return P.personal(EST, SHOCKS, USD, RETS, inp, PARAMS, allowed, "2026-12", unverified)


def test_target_volatility_and_choice_by_brute_force():
    r = run(3_000_000, 40_000, 23, 0.5)
    tv, s = r["target_volatility"], r["risk_profile"]["s"]
    assert tv["sigma_target"] == pytest.approx(tv["sigma_min"] + s * (tv["sigma_maxret"] - tv["sigma_min"]))
    base = P.base_grid((True,) * 4, 0.40)
    sig = np.sqrt(np.einsum("ij,jk,ik->i", base, COV, base))
    assert tv["sigma_min"] == pytest.approx(sig.min())
    w = np.array(r["selected"]["weights"])
    assert r["selected"]["volatility"] <= tv["sigma_target"] + 1e-12 and (w[1:] <= 0.4 + 1e-12).all()
    # no portfolio of the grid within the target, the loss limit and the floor has a higher expected return
    ok = sig <= tv["sigma_target"] + 1e-12
    assert (base[ok] @ MU).max() == pytest.approx(w @ MU)


def test_almost_saved_keeps_enpf_when_nbk_passes():
    r = run(15_000_000, 40_000, 5, 1.0, current=[1, 0, 0, 0, 0])
    assert r["risk_profile"]["hcr"] < 0.10
    assert (r["investment_decision"], r["decision_rule"]) == ("KEEP_ENPF", 4)
    assert r["weights"] == [1, 0, 0, 0, 0] and r["rebalance"]["turnover"] == 0 and r["action"] == "DO_NOTHING"
    # the 58-year-old new worker (HCR 0.85) is not caught by rule 4
    assert run(200_000, 30_000, 5, 0.5)["decision_rule"] != 4


def test_zero_loss_limit_is_infeasible_and_risk_is_never_raised():
    r = run(3_000_000, 40_000, 23, 0.5, limit=0)
    assert r["investment_decision"] == "INFEASIBLE" and r["action"] == "DO_NOTHING" and r["weights"] is None
    assert r["breach"] == ["loss_limit"] and r["nbrk_check"]["pass"] is False      # 100% NBK still reported
    # a manual NBK share above the target volatility is infeasible, not moved to a riskier target
    hi = run(3_000_000, 40_000, 23, 0.0, nbrk=100)
    assert hi["investment_decision"] == "INFEASIBLE" and "risk_target" in hi["breach"]


def test_unverified_fact_gives_caution_with_the_reason():
    r = run(150_000, 40_000, 42, 1.0, unverified=("retirement_age_return_to_nbk",))
    assert r["investment_decision"] in ("TRANSFER_CAUTION", "KEEP_ENPF")
    if r["investment_decision"] == "TRANSFER_CAUTION":
        assert r["decision_reasons"] == ["unverified:retirement_age_return_to_nbk"]


def test_payout_and_missing_inputs_need_no_data():
    contrib = P.contribution_summary("opv", 0, False, None, False, 0.10)
    for years, savings, want in ((0, 1_000_000, "PAYOUT"), (10, 0, "DATA_MISSING")):
        inp = P.inputs(savings=savings, contribution=contrib, years=years, months_left=12 * years,
                       answers=[1, 1, 1], limit=None, nbrk=None, current=None)
        assert P.personal(None, None, None, None, inp, PARAMS, (), "2026-12")["investment_decision"] == want


def test_schedule_next_review_and_glide_node():
    s = P.schedule(11, PARAMS["glide_nodes"], "2026-12")
    assert s["next_review"] == "2027-12" and s["next_glide_node"] == {"years": 10, "in_years": 1, "c": 0.55}
    assert P.schedule(3, PARAMS["glide_nodes"], "2026-12")["next_glide_node"] is None


# ---------------------------------------------------------------------------- API on the snapshot

needs_data = pytest.mark.skipif(not (config.RAW_DIR / "nbk_base_rate.json").exists(), reason="no data snapshot")


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    import app
    return TestClient(app.app)


BODY = dict(age=40, sex="male", amount=3_000_000, contribution=40_000, objective="personal", nbrk_mode="auto",
            rt_answers=[0.5, 0.5, 0.5], limit=None)


@needs_data
@pytest.mark.parametrize("age, S, C, rt", [(21, 150_000, 40_000, 1), (40, 3_000_000, 40_000, 0.5),
                                           (52, 6_000_000, 50_000, 0.5), (58, 200_000, 30_000, 0.5),
                                           (58, 15_000_000, 40_000, 1)])
def test_api_control_clients_on_todays_data(client, age, S, C, rt):
    """Recorded on the snapshot (estimates to 2026-09): 100% NBK fails the real-return floor, so rules 4 and 6
    cannot fire and every control client gets rule 7 (DECISIONS #58)."""
    d = client.post("/api/advisor", json={**BODY, "age": age, "amount": S, "contribution": C,
                                          "rt_answers": [rt] * 3}).json()
    assert d["investment_decision"] == "TRANSFER_CAUTION" and d["decision_rule"] == 7
    assert d["decision_reasons"] == ["nbrk_failed:real_floor"]
    assert d["nbrk_check"]["filters"]["real_floor"]["pass"] is False and d["nbrk_check"]["pass"] is False
    w = d["weights"]
    assert sum(w) == pytest.approx(1) and max(w[1:]) <= 0.4 + 1e-9
    assert d["selected"]["volatility"] <= d["target_volatility"]["sigma_target"] + 1e-12
    assert d["model_version"] and d["calculation_windows"]["estimates"]["months"] == 24


@needs_data
def test_api_decision_scenarios(client):
    assert client.post("/api/advisor", json={**BODY, "age": 66}).json()["investment_decision"] == "PAYOUT"
    z = client.post("/api/advisor", json={**BODY, "limit": 0}).json()
    assert z["investment_decision"] == "INFEASIBLE" and "loss_limit" in z["breach"]
    a100 = client.post("/api/advisor", json={**BODY, "nbrk_mode": "manual", "nbrk": 100}).json()
    assert a100["investment_decision"] == "INFEASIBLE" and set(a100["breach"]) == {"risk_target", "real_floor"}
    assert a100["nbrk_check"]["volatility"] is not None                    # 100% NBK always shown


@needs_data
def test_api_profile_only_and_sex_not_given(client):
    d = client.post("/api/advisor", json={**BODY, "rt_answers": None, "sex": "unspecified"}).json()
    assert d["investment_decision"] is None and d["risk_profile"]["s"] is None
    assert d["retirement"]["retire_age"] == 61 and d["risk_profile"]["years"] == 21
    assert d["risk_profile"]["hcr"] is not None


@needs_data
def test_api_current_weights_and_refusals(client):
    d = client.post("/api/advisor", json={**BODY, "current_weights": {"NBRK": 100}}).json()
    assert d["rebalance"]["turnover"] == pytest.approx(0.5 * sum(abs(w - c) for w, c in
                                                                 zip(d["weights"], [1, 0, 0, 0, 0])))
    assert d["rebalance"]["amount"] == pytest.approx(d["rebalance"]["turnover"] * 3_000_000)
    assert client.post("/api/advisor", json={**BODY, "current_weights": {"NBRK": 90}}).status_code == 422
    assert client.post("/api/advisor", json={**BODY, "rt_answers": [0.2, 1, 1]}).status_code == 422
    assert client.post("/api/advisor", json={**BODY, "nbrk_mode": "manual", "nbrk": 33}).status_code == 422
    # the five existing objectives still need sex and savings above 0
    legacy = {**BODY, "objective": "variance", "nbrk": 25}
    assert client.post("/api/advisor", json={**legacy, "sex": "unspecified"}).status_code == 422
    assert client.post("/api/advisor", json={**legacy, "amount": 0}).status_code == 422


@needs_data
def test_sensitivity_table_base_rows_match_the_screen(client):
    """T-15: annex/personal_sensitivity.csv starts from the same numbers as the tab (base row = API)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("ps", config.ROOT / "scripts" / "personal_sensitivity.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    rows = mod.rows()
    assert len(rows) == 5 * 17
    for name, age, S, C, rt in mod.CLIENTS:
        base = next(r for r in rows if r["client"] == name and r["group"] == "base")
        d = client.post("/api/advisor", json={**BODY, "age": age, "amount": S, "contribution": C,
                                              "rt_answers": [rt] * 3}).json()
        assert [base[k] for k in A.FUNDS] == pytest.approx(d["weights"])
        assert base["investment_decision"] == d["investment_decision"] and base["pwd"] == 0
