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
    from pfe.data import registry
    assert set(o["series"]) == {config.BENCHMARK, *registry.manager_keys()}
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


# --- product v3 ---

def test_static_route_cannot_leave_the_frontend_folder(client):
    """Code review 2026-11-20: '..%2f' must not serve files outside frontend/dist/."""
    for url in ["/..%2f..%2fapp.py", "/..%2f..%2fconfig%2fipm_registry.yaml", "/%2e%2e/%2e%2e/app.py"]:
        r = client.get(url)
        assert "BOOT =" not in r.text and "entities:" not in r.text, url


def test_eligibility_endpoint_80_year_old(client):
    e = client.get("/api/eligibility?age=80").json()
    st = {k: v["status"] for k, v in e["statuses"].items()}
    assert st["ALATAU"] == "unavailable_age" and st["HGM"] == "closed_to_new_transfers" and st["NBRK"] == "available"
    assert client.get("/api/eligibility?age=17").status_code == 422
    assert client.get("/api/eligibility?age=30&sex=x").status_code == 422


def test_selection_gives_one_printed_common_window(client):
    o = client.get("/api/overview?manager=BCC&keys=NBRK,BCC,HF&window=5Y").json()
    w = o["window"]
    assert set(o["series"]) == {"NBRK", "BCC", "HF"}
    assert w["start"] == o["coverage"]["HF"]["first"] and w["limited_by"] == "HF"
    for s in o["series"].values():                       # every line starts at the same month
        assert s["first"] == w["start"] and not s["partial"]
    assert o["kpi"]["window"]["start"] == w["start"] and o["kpi"]["window"]["months"] == w["months"]
    assert set(o["specialists"]) == {"NBRK", "BCC", "HF"}
    longer = client.get("/api/overview?manager=BCC&keys=NBRK,BCC&window=5Y").json()["window"]
    assert longer["months"] > w["months"] and longer["limited_by"] is None


def test_selection_rules(client):
    assert client.get("/api/overview?manager=HF&keys=NBRK,BCC").status_code == 400        # focus not ticked
    assert client.get("/api/overview?keys=NBRK,NOPE").status_code == 400
    only_enpf = client.get("/api/overview?keys=NBRK").json()
    assert only_enpf["kpi"] is None and set(only_enpf["series"]) == {"NBRK"}


def test_forecast_horizon_is_bounded(client):
    assert client.post("/api/forecast", json={"age": 16, "retire_age": 90}).status_code == 422
    assert client.post("/api/forecast", json={"age": 18, "retire_age": 71}).status_code == 422


def test_only_enpf_is_ticked_at_start_and_logos_are_served(client):
    # Team decision 2026-11-20 (DECISIONS #35): only ENPF/NBK ticked when the site opens.
    ents = client.get("/api/meta").json()["entities"]
    assert [e["data_key"] for e in ents if e["default_selected"]] == [config.BENCHMARK]
    for e in ents:
        if e["logo"]:
            assert client.get("/" + e["logo"]).status_code == 200, e["logo"]


def test_strategy_weights_sum_to_one_and_the_backtest_ends_where_evidence_ends(client):
    d = client.get("/api/strategy?age=45&amount=3000000").json()
    today, bt = d["today"], d["backtest"]
    assert sum(today["weights"].values()) == pytest.approx(1.0)
    assert all(w >= 0 for w in today["weights"].values())
    assert sum(today["kzt"].values()) == pytest.approx(3_000_000)
    assert bt["test_locked"] is (not config.TEST_OPENED)
    last = config.WINDOWS["test" if config.TEST_OPENED else "validation"][1]
    assert bt["window"]["end"] <= last
    assert set(bt["portfolios"]) == {"strategy", "benchmark", "equal", "gmv"}


def test_strategy_respects_age_limits(client):
    d = client.get("/api/strategy?age=65&sex=male").json()["today"]
    assert d["weights"].get("ALATAU", 0) == 0                     # Alatau: men under 60 only
    assert "HGM" not in d["weights"]                              # closed to new transfers
