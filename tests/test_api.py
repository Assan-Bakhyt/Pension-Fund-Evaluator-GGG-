"""The product API (app.py): every screen answers from the snapshot, no deposit comparison (F1),
composition shares add up (F7), and the Rule Lab equals evidence/rule_lab.json (B4)."""

import json

import pytest

from pfe import config

pytestmark = pytest.mark.skipif(not (config.RAW_DIR / "nbk_base_rate.json").exists(), reason="no data snapshot")


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    import app
    return TestClient(app.app)


@pytest.mark.parametrize("url", ["/api/meta", "/api/overview", "/api/overview?mode=real&window=MAX&manager=HF",
                                 "/api/risk?amount=3000000", "/api/split?share=0.3", "/api/composition", "/api/rulelab", "/api/trials"])
def test_endpoints_answer(client, url):
    assert client.get(url).status_code == 200


def test_no_deposit_comparison_in_any_screen(client):
    for url in ["/api/meta", "/api/overview", "/api/risk", "/api/composition"]:
        text = json.dumps(client.get(url).json()).lower()
        assert "deposit_rate" not in text and "nbk_deposit" not in text and "bank deposit" not in text, url


def test_overview_compares_managers_with_enpf_on_the_same_window(client):
    o = client.get("/api/overview?window=5Y").json()
    assert set(o["series"]) == {config.BENCHMARK, *config.CHOICES}
    assert o["window"]["end"] == client.get("/api/meta").json()["as_of"]          # ends at the latest month (F6)
    m2 = o["kpi"]["m2"]
    assert m2["lo"] <= m2["point"] <= m2["hi"] and 0 <= m2["p_holm"] <= 1


def test_composition_shares_add_up(client):
    for key, f in client.get("/api/composition").json()["funds"].items():
        if "missing" in f:
            continue
        assert sum(c["share"] for c in f["classes"]) == pytest.approx(1.0)
        assert sum(c["share"] for c in f["currency"]) == pytest.approx(1.0)
        assert f["totals_match"], key
        assert f["as_of"]


def test_forecast_validates_and_is_deterministic(client):
    assert client.post("/api/forecast", json={"age": 60, "retire_age": 55}).status_code == 400
    a = client.post("/api/forecast", json={"age": 50, "retire_age": 55}).json()
    b = client.post("/api/forecast", json={"age": 50, "retire_age": 55}).json()
    assert a == b and a["months"] == 60


def test_rule_lab_equals_the_evidence_file(client):
    from pfe.data.rulelab import RULE_LAB_JSON, build_rule_lab
    payload = client.get("/api/rulelab").json()
    assert payload == json.loads(json.dumps(build_rule_lab()))
    assert RULE_LAB_JSON.exists(), "run python scripts/make_evidence.py"
    assert payload == json.loads(RULE_LAB_JSON.read_text(encoding="utf-8"))


def test_specialists_table_equals_the_core_formulas(client):
    """Every GA1 metric shown under "For specialists" is the core formula on the same months."""
    import pandas as pd
    from pfe.core import metrics, views
    from pfe.data import enpf
    o = client.get("/api/overview?manager=BCC&window=5Y").json()
    row = o["specialists"]["BCC"]
    frame, *_ = enpf.build_monthly_dataset()
    rets = views.monthly_returns(frame, [config.BENCHMARK, "BCC"], enpf.CPI_COL, enpf.RF_COL)
    df = pd.concat({"r": rets["BCC"], "b": rets[config.BENCHMARK], "rf": rets["rf"]}, axis=1).dropna()
    df = df[(df.index >= pd.Period(o["window"]["start"], "M")) & (df.index <= pd.Period(o["window"]["end"], "M"))]
    x = metrics.excess(df["r"], df["rf"])
    assert row["months"] == len(df)
    assert row["sharpe"] == pytest.approx(metrics.sharpe(x))
    assert row["beta"] == pytest.approx(metrics.beta_alpha_r2(x, metrics.excess(df["b"], df["rf"]))["beta"])
    assert row["te"] == pytest.approx(metrics.tracking_error(df["r"], df["b"]))
    assert row["cagr"] == pytest.approx(o["kpi"]["cagr"])          # same window as the headline


def test_split_transfer_lies_between_all_in_options(client):
    s = client.get("/api/split?manager=BCC&window=5Y&amount=1000000&share=0.5").json()
    lo, hi = sorted([s["all_enpf_kzt"], s["all_manager_kzt"]])
    assert lo <= s["one_off_kzt"] <= hi
    assert client.get("/api/split?share=0").json()["one_off_kzt"] == pytest.approx(
        client.get("/api/split?share=0").json()["all_enpf_kzt"])


def test_honesty_lists_months_dropped_for_a_short_history(client):
    """Halyk Finance starts in 2023: its missing months in a 5-year window are listed, not hidden."""
    h = client.get("/api/overview?manager=HF&window=5Y").json()["honesty"]
    assert h["dropped_in_window"] and h["dropped_in_window"][0] == client.get("/api/overview?window=5Y").json()["window"]["start"]
