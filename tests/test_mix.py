"""Product v3 §8.3–8.5 — pension mix maths (known answers, SYNTHETIC data) and the /api/mix rules."""

import numpy as np
import pandas as pd
import pytest

from pfe import config
from pfe.core import metrics
from pfe.core import mix as mx

IDX = pd.period_range("2020-01", periods=24, freq="M")
BOOT = {"block": 3, "draws": 200, "seed": 1, "level": 0.90}


def frame(**cols) -> pd.DataFrame:
    return pd.DataFrame({k: pd.Series(v, index=IDX[:len(v)]) for k, v in cols.items()})


# --- weights (8.3) ---

def test_enpf_gets_the_remainder():
    w = mx.full_weights({"A": 0.4, "B": 0.3}, "E")
    assert w["E"] == pytest.approx(0.3) and sum(w.values()) == pytest.approx(1.0)
    assert mx.full_weights({}, "E") == {"E": 1.0}
    assert mx.full_weights({"A": 1.0}, "E") == {"E": 0.0, "A": 1.0}          # up to 100%: no threshold


@pytest.mark.parametrize("weights,locked", [({"A": 0.7, "B": 0.4}, ()), ({"A": -0.1}, ()), ({"A": 0.2}, {"A"}),
                                            ({"A": float("nan")}, ())])
def test_impossible_weights_are_rejected(weights, locked):
    with pytest.raises(mx.MixError):
        mx.full_weights(weights, "E", frozenset(locked))


def test_a_locked_manager_with_zero_weight_is_fine():
    assert mx.full_weights({"A": 0.0, "B": 0.5}, "E", frozenset({"A"})) == {"E": 0.5, "B": 0.5}


def test_equal_split_preset():
    assert mx.equal_split(["E", "A", "B", "C"], "E") == {"A": 0.25, "B": 0.25, "C": 0.25}
    assert mx.equal_split(["A", "B"], "E") == {"A": 0.5, "B": 0.5}


# --- buy-and-hold maths (8.3, 8.4) ---

def test_all_in_enpf_equals_the_enpf_series():
    rng = np.random.default_rng(3)
    df = frame(E=rng.normal(0.008, 0.01, 24), A=rng.normal(0.01, 0.02, 24))
    r = mx.mix_returns(mx.buy_and_hold(df, {"E": 1.0, "A": 0.0}))
    assert np.allclose(r.to_numpy(), df["E"].to_numpy(), atol=1e-15)


def test_buy_and_hold_known_answer_two_months():
    # 50/50; A: +10% then 0%, E: 0% then +10%. Values: A 0.55 → 0.55, E 0.50 → 0.55; total 1.05 → 1.10.
    df = frame(E=[0.0, 0.10], A=[0.10, 0.0])
    parts = mx.buy_and_hold(df, {"E": 0.5, "A": 0.5})
    assert parts.sum(axis=1).tolist() == pytest.approx([1.05, 1.10])
    assert mx.mix_returns(parts).tolist() == pytest.approx([0.05, 1.10 / 1.05 - 1])
    gains = {c["key"]: c["gain_kzt"] for c in mx.contributions(parts, {"E": 0.5, "A": 0.5}, 1000)}
    assert gains == pytest.approx({"A": 50.0, "E": 50.0}) and sum(gains.values()) == pytest.approx(100.0)


def test_buy_and_hold_equals_annual_rebalance_when_returns_are_equal():
    r = np.full(24, 0.01)
    df = frame(E=r, A=r, B=r)
    w = {"E": 0.3, "A": 0.4, "B": 0.3}
    a = mx.mix_returns(mx.buy_and_hold(df, w))
    b = mx.mix_returns(mx.annual_rebalance(df, w))
    assert np.allclose(a, b) and np.allclose(a, 0.01)


def test_annual_rebalance_differs_in_a_known_toy_case():
    # 13 months: A +10% every month, E flat. 50/50. Buy-and-hold keeps A's growth; the rebalance in month 13
    # resets to 50/50 before month 13's return.
    df = frame(E=[0.0] * 13, A=[0.10] * 13)
    w = {"E": 0.5, "A": 0.5}
    bh = mx.buy_and_hold(df, w).sum(axis=1).iloc[-1]
    rb = mx.annual_rebalance(df, w).sum(axis=1).iloc[-1]
    v12 = 0.5 + 0.5 * 1.1 ** 12
    assert bh == pytest.approx(0.5 + 0.5 * 1.1 ** 13)
    assert rb == pytest.approx(v12 / 2 + v12 / 2 * 1.1)
    assert bh > rb


def test_two_asset_toy_mix_hand_computed():
    """
    Hand-computed (Claude Code with the instructor's permission, AI_USE.md 2026-12-11). 60% ENPF (E), 40% A, buy-and-hold.
    Month 1: E +1%, A +10% -> E 0.6·1.01 = 0.606, A 0.4·1.10 = 0.44, total 1.046 -> r₁ = 4.6% (= 0.6·1% + 0.4·10%).
    Month 2: E +2%, A −5% -> E 0.606·1.02 = 0.61812, A 0.44·0.95 = 0.418, total 1.03612 -> r₂ = 1.03612/1.046 − 1.
    Weights in month 2 have drifted: A 0.44/1.046 = 42.07%, so r₂ ≠ 0.6·2% + 0.4·(−5%) = −0.8%.
    Contribution of A in ₸ for 1 000 000: 1 000 000·(0.418 − 0.4) = 18 000; of E: 1 000 000·(0.61812 − 0.6) = 18 120.
    """
    df = frame(E=[0.01, 0.02], A=[0.10, -0.05])
    parts = mx.buy_and_hold(df, {"E": 0.6, "A": 0.4})
    r = mx.mix_returns(parts)
    assert r.iloc[0] == pytest.approx(0.046, abs=1e-12)
    assert r.iloc[1] == pytest.approx(1.03612 / 1.046 - 1, abs=1e-12)
    assert r.iloc[1] != pytest.approx(-0.008, abs=1e-6)
    got = {c["key"]: c["gain_kzt"] for c in mx.contributions(parts, {"E": 0.6, "A": 0.4}, 1_000_000)}
    assert got["A"] == pytest.approx(18_000, abs=1e-6) and got["E"] == pytest.approx(18_120, abs=1e-6)
    assert sum(got.values()) == pytest.approx(1_000_000 * (1.03612 - 1), abs=1e-6)     # = total gain 36 120


# --- diversification effect (8.5) ---

def test_diversification_effect_is_zero_for_identical_series():
    rng = np.random.default_rng(5)
    x = rng.normal(0.01, 0.02, 24)
    df = frame(E=x, A=x)
    w = {"E": 0.5, "A": 0.5}
    r = mx.mix_returns(mx.buy_and_hold(df, w))
    assert mx.diversification_effect(df, w, r) == pytest.approx(0.0, abs=1e-12)


def test_diversification_effect_positive_for_negatively_correlated_pair():
    x = np.array([0.02, -0.01] * 12)
    df = frame(E=0.005 + x, A=0.005 - x)
    w = {"E": 0.5, "A": 0.5}
    r = mx.mix_returns(mx.annual_rebalance(df, w, every=1))      # kept at 50/50: swings cancel exactly
    assert metrics.correlation(df["E"], df["A"]) == pytest.approx(-1.0)
    assert mx.diversification_effect(df, w, r) == pytest.approx(metrics.annual_vol(df["E"]))
    r_bh = mx.mix_returns(mx.buy_and_hold(df, w))
    assert mx.diversification_effect(df, w, r_bh) > 0


def test_evaluate_is_deterministic_and_complete():
    rng = np.random.default_rng(7)
    df = frame(E=rng.normal(0.008, 0.01, 24), A=rng.normal(0.01, 0.02, 24))
    rf = pd.Series(0.004, index=IDX)
    pi = pd.Series(0.007, index=IDX)
    w = mx.full_weights({"A": 0.4}, "E")
    a = mx.evaluate(df, rf, pi, w, "E", 1e6, "none", BOOT)
    b = mx.evaluate(df, rf, pi, w, "E", 1e6, "none", BOOT)
    assert a["m2"] == b["m2"] and a["final_kzt"] == b["final_kzt"]
    assert sum(c["gain_kzt"] for c in a["contributions"]) == pytest.approx(a["final_kzt"] - 1e6)
    assert a["m2"]["lo"] <= a["m2"]["point"] <= a["m2"]["hi"]
    with pytest.raises(mx.MixError):
        mx.evaluate(df, rf, pi, w, "E", 1e6, "monthly", BOOT)


# --- API (snapshot) ---

needs_data = pytest.mark.skipif(not (config.RAW_DIR / "nbk_base_rate.json").exists(), reason="no data snapshot")


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    import app
    return TestClient(app.app)


@needs_data
def test_api_mix_40_30_rest_enpf(client):
    d = client.post("/api/mix", json={"weights_pct": {"BCC": 40, "ALATAU": 30}, "keys": ["NBRK", "BCC", "ALATAU"],
                                      "age": 35, "sex": "male"}).json()
    assert d["remainder"] == pytest.approx(0.3) and d["remainder_pct"] == 30 and d["hypothetical"] is True
    assert d["window"]["start"] == d["path"][1]["month"] and d["path"][-1]["value"] == pytest.approx(d["final_kzt"])
    assert d["presets"]["example"] == {"BCC": 40, "ALATAU": 30} and "all_benchmark" in d["presets"]
    assert set(d["component_paths"]) == {"NBRK", "BCC", "ALATAU"}


@needs_data
def test_api_mix_all_in_enpf_equals_enpf(client):
    d = client.post("/api/mix", json={"weights_pct": {}, "keys": ["NBRK"]}).json()
    o = client.get("/api/overview?keys=NBRK").json()
    assert d["final_kzt"] == pytest.approx(o["series"]["NBRK"]["path"][-1]["value"] * d["amount"] / o["amount"])


@needs_data
def test_api_mix_refuses_locked_or_too_much(client):
    assert client.post("/api/mix", json={"weights_pct": {"HGM": 10}}).status_code == 422                     # closed
    assert client.post("/api/mix", json={"weights_pct": {"ALATAU": 30}, "age": 80}).status_code == 422       # age
    over = client.post("/api/mix", json={"weights_pct": {"BCC": 80, "CENTRAS": 30}})                         # > 100%
    assert over.status_code == 422 and over.json()["detail"]["code"] == "over_100"
    assert client.post("/api/mix", json={"weights_pct": {"NBRK": 50}}).status_code == 400                   # remainder only
    assert client.post("/api/mix", json={"weights_pct": {"BCC": 40}, "rebalance": "monthly"}).status_code == 422
    no_example = client.post("/api/mix", json={"weights_pct": {}, "keys": ["NBRK", "BCC", "ALATAU"], "age": 80}).json()
    assert "example" not in no_example["presets"]
