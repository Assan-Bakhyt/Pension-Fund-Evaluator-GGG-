"""Strategy tab (Pension Advisor 2.0, pfe.core.advisor): known answers on the specification's parameters,
the age rules (retirement age 63/61, managers' age limits) and the contributions projection."""

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from pfe import config
from pfe.core import advisor as A

# Parameters of the HTML/JS demo in the specification (not the app's data): known answers only
MU = np.array([0.082, 0.111, 0.154, 0.109, 0.108])
SIG = np.array([0.0494, 0.0343, 0.0379, 0.0290, 0.0424])
COV = 0.35 * np.outer(SIG, SIG)
np.fill_diagonal(COV, SIG ** 2)
# The demo has no real means: a positive monthly real mean for every fund keeps the real-return floor slack,
# so the demo's known answers still hold (the floor is tested separately below).
MU_REAL = MU / 12 - 0.005
EST = (MU, COV, (1 + MU) ** (1 / 12) - 1, MU_REAL, 0.0)
USD = np.array([0.41, 0.40, 0.25, 0.35, 0.32])
FX_SHOCK = -0.20                                         # the demo's illustrative currency shock
DEMO = {"forecast_start": "2026-12", "horizon_months": 24, "nbrk_presets": [100, 75, 50, 25, 0],
        "example_fall": 0.10,
        "private_down": [-0.02, -0.08, -0.15, -0.06, -0.10],
        "nbrk_down": [-0.10, -0.04, -0.05, -0.03, -0.05],
        "market_crisis": [-0.08, -0.12, -0.15, -0.09, -0.12]}
SHOCKS = A.shock_matrix(DEMO, USD, FX_SHOCK)
RULE = {"male": 63, "female": 61}
# Currency structure per fund in the form of advisor.fund_currencies (KZT + USD = 100%, one date)
CCY = {k: {"as_of": "2026-10-01", "shares": {"KZT": 1 - u, "USD": u}} for k, u in zip(A.FUNDS, USD)}


def calc(inp, allowed=(True,) * 4):
    return A.calculate(EST, DEMO, inp, CCY, FX_SHOCK, RULE, allowed)


def inputs(**kw):
    base = dict(age=30, sex="male", amount=300_000, contribution=25_000, contribution_growth=20, growth_from_month=13,
                nbrk=50, objective="parity", limit=None, inflation=10, fx_change=-10)
    return SimpleNamespace(**{**base, **kw})


def test_all_in_nbk_matches_the_specification():
    r = A.select(EST, SHOCKS, USD, 100, "return", None)
    assert r["weights"] == [1.0, 0.0, 0.0, 0.0, 0.0]
    assert r["annual_return"] == pytest.approx(0.082)
    assert r["volatility"] == pytest.approx(0.0494)
    assert r["worst"] == pytest.approx(-0.10)            # NBK portfolio falls 10%
    assert r["stresses"]["fx_down"] == pytest.approx(-0.082)   # 41% USD × −20%


@pytest.mark.parametrize("nbrk, ret, vol, worst, usd", [
    (75, 0.0916, 0.0405, -0.0896, 0.3904), (50, 0.1013, 0.0328, -0.0992, 0.3708),
    (25, 0.1109, 0.0272, -0.1089, 0.3511), (0, 0.1206, 0.0252, -0.1185, 0.3315)])
def test_risk_parity_cards_match_the_demo(nbrk, ret, vol, worst, usd):
    """The 'risk balance' cards of the demo screenshots (to the hundredth of a percent)."""
    r = A.select(EST, SHOCKS, USD, nbrk, "parity", None)
    assert round(r["annual_return"], 4) == ret and round(r["volatility"], 4) == vol
    assert round(r["worst"], 4) == worst and round(r["usd_share"], 4) == usd


def test_max_return_with_a_10pct_limit():
    """Specification §6 (10 mln ₸, 25% NBK, max return, limit 10%). The specification's portfolio
    (Centras 25% / BCC 75% of the private part) passes the limit, but the 5-point grid has a better one:
    HF 5% / Centras 25% / BCC 70% — 11.076% instead of 11.069%, worst stress −9.9875% (still within 10%)."""
    r = A.select(EST, SHOCKS, USD, 25, "return", 10)
    assert r["status"] == "FEASIBLE"
    assert r["private_weights"] == pytest.approx([0.05, 0.25, 0.70, 0.0])
    assert r["annual_return"] == pytest.approx(0.1107625)
    assert r["worst"] == pytest.approx(-0.099875) and r["worst"] >= -0.10
    spec = np.array([0.25, 0, 0.75 * 0.25, 0.75 * 0.75, 0])
    assert spec @ MU == pytest.approx(0.1106875) and (SHOCKS @ spec).min() == pytest.approx(-0.09875)
    assert spec @ MU < r["annual_return"]


def test_portfolio_allocation_example_of_the_specification():
    """Portfolio block §1–2: 10 mln ₸, 25% NBK, Centras 25% / BCC 75% of the private part ->
    18.75% / 56.25% of all savings, 2 500 000 / 1 875 000 / 5 625 000 ₸, μ = 11.07%, σ = 2.74%, worst −9.875%.
    (Only Centras and BCC are allowed here, so the grid's best within the 10% limit is the specification's portfolio.)"""
    allowed = (False, True, True, False)
    res = calc(inputs(amount=10_000_000, nbrk=25, objective="return", limit=10), allowed)
    assert res["private_weights"] == pytest.approx([0, 0.25, 0.75, 0])
    assert res["weights"] == pytest.approx([0.25, 0, 0.1875, 0.5625, 0])
    assert res["initial"] == pytest.approx([2_500_000, 0, 1_875_000, 5_625_000, 0])
    assert sum(res["initial"]) == pytest.approx(10_000_000)
    assert res["annual_return"] == pytest.approx(0.1106875)
    assert round(res["volatility"], 4) == 0.0274
    assert res["worst"] == pytest.approx(-0.09875) and res["loss"] == pytest.approx(987_500)


def test_risk_parity_screenshot_amounts():
    """Demo screenshot: 300 000 ₸, 50% NBK, risk balance -> 150 000 / 37 500 / 37 500 / 45 000 / 30 000 ₸."""
    res = calc(inputs())
    assert res["initial"] == pytest.approx([150_000, 37_500, 37_500, 45_000, 30_000])


def test_infeasible_limit_is_do_nothing_without_target_weights():
    """R4: no grid point meets L -> Infeasible, Do Nothing, no target weights; the breach is named."""
    r = A.select(EST, SHOCKS, USD, 100, "equal", 5)              # 100% NBK falls 10% > 5%
    assert r["status"] == "INFEASIBLE" and r["action"] == "DO_NOTHING" and r["breach"] == ["loss_limit"]
    assert r["weights"] is None and r["worst"] is None and r["annual_return"] is None


# ------------------------------------------------------------------------------- real-return floor (R3–R4)

# Only Centras beats inflation on average: NBK −0.2%, HF/BCC/Alatau slightly negative, Centras +0.36% a month
MU_REAL_MIXED = np.array([-0.0022, -0.0001, 0.0036, -0.0001, -0.0003])
EST_MIXED = (MU, COV, EST[2], MU_REAL_MIXED, 0.0)


@pytest.mark.parametrize("objective", A.OBJECTIVES)
def test_real_floor_holds_for_all_five_objectives(objective):
    r = A.select(EST_MIXED, SHOCKS, USD, 50, objective, None)
    assert r["status"] == "FEASIBLE" and r["real_mean"] >= 0
    assert np.asarray(r["weights"]) @ MU_REAL_MIXED == pytest.approx(r["real_mean"])
    assert r["real_hist"] == pytest.approx((1 + r["real_mean"]) ** 12 - 1)


def test_real_floor_makes_100pct_nbk_infeasible():
    """R4: at a = 1 the only candidate is 100% NBK, still subject to the floor."""
    r = A.select(EST_MIXED, SHOCKS, USD, 100, "variance", None)
    assert r["status"] == "INFEASIBLE" and r["breach"] == ["real_floor"] and r["weights"] is None
    assert A.select(EST_MIXED, SHOCKS, USD, 100, "variance", None, real_floor=False)["status"] == "FEASIBLE"


def test_floor_and_limit_each_attainable_but_never_together():
    """Real means ±0.2%: the floor needs at least half of the private part in Centras, and then the market
    crisis is at least ½·15% + ½·9% = 12% > 10%. At 0% NBK each constraint alone can be met, both cannot."""
    est = (MU, COV, EST[2], np.array([-0.002, -0.002, 0.002, -0.002, -0.002]), 0.0)
    r = A.select(est, SHOCKS, USD, 0, "return", 10)
    floor_only = A.select(est, SHOCKS, USD, 0, "return", None)
    limit_only = A.select(est, SHOCKS, USD, 0, "return", 10, real_floor=False)
    assert floor_only["status"] == "FEASIBLE" and limit_only["status"] == "FEASIBLE"
    assert r["status"] == "INFEASIBLE" and r["breach"] == ["real_floor", "loss_limit"]


def test_infeasible_calculation_issues_no_target_weights_and_reports_both_comparisons():
    """R4 + R6: Do Nothing -> no allocation, currency block or projection; 100% NBK is reported as the benchmark
    and the same objective without the floor as a labelled comparison."""
    res = A.calculate(EST_MIXED, DEMO, inputs(nbrk=100, objective="variance"), CCY, FX_SHOCK, RULE)
    assert res["status"] == "INFEASIBLE" and res["action"] == "DO_NOTHING"
    assert res["initial"] is None and res["currency"] is None and res["months"] == [] and res["year"] is None
    bench, nf = res["comparisons"]["benchmark"], res["comparisons"]["no_floor"]
    assert bench["weights"] == [1.0, 0, 0, 0, 0] and bench["real_floor_ok"] is False
    assert bench["annual_return"] == pytest.approx(MU[0]) and bench["worst"] == pytest.approx(-0.10)
    assert bench["real_mean"] == pytest.approx(MU_REAL_MIXED[0])
    assert bench["real_return"] == pytest.approx((1 + MU[0]) / 1.10 - 1)          # display scenario, π = 10%
    assert nf["status"] == "FEASIBLE" and nf["real_floor_ok"] is False and nf["real_floor"] is False
    assert res["profile"]["horizon_months"] == 24                                   # the profile is still shown


def test_feasible_calculation_reports_the_comparison_without_the_floor():
    res = A.calculate(EST_MIXED, DEMO, inputs(nbrk=25, objective="variance"), CCY, FX_SHOCK, RULE)
    nf = res["comparisons"]["no_floor"]
    assert res["status"] == "FEASIBLE" and res["real_mean"] >= 0
    assert nf["status"] == "FEASIBLE" and nf["volatility"] <= res["volatility"] + 1e-12   # the floor can only cost risk
    assert nf["nbrk"] == 25 and nf["objective"] == "variance"


# ------------------------------------------------------------------------------- estimation (R3)

def _levels(n=25, seed=1):
    rng = np.random.default_rng(seed)
    r = rng.normal(0.008, 0.01, size=(n - 1, len(A.FUNDS)))
    months = pd.period_range("2024-09", periods=n, freq="M")
    return pd.DataFrame(100 * np.cumprod(np.vstack([np.ones(len(A.FUNDS)), 1 + r]), axis=0),
                        index=months, columns=list(A.FUNDS))


def test_estimate_uses_ledoit_wolf_and_the_historical_real_mean():
    from pfe.core import strategy as S
    levels = _levels()
    pi = pd.Series(0.006, index=levels.index)
    annual, cov, _, mu_real, delta = A.estimate(levels, pi)
    rets = levels.pct_change().iloc[1:]
    lw, d = S.ledoit_wolf_cc(rets.to_numpy())
    assert cov == pytest.approx(lw * 12) and delta == pytest.approx(d)
    assert annual == pytest.approx(rets.mean().to_numpy() * 12)
    assert mu_real == pytest.approx((((1 + rets) / 1.006) - 1).mean().to_numpy())
    sample = A.estimate(levels, pi, covariance="sample")[1]
    assert sample == pytest.approx(rets.cov().to_numpy() * 12)                      # sensitivity comparator (n − 1)


def test_estimate_refuses_without_cpi():
    levels = _levels()
    pi = pd.Series(0.006, index=levels.index[:-1])                                   # last month has no CPI
    with pytest.raises(A.DataGap, match="CPI") as e:
        A.estimate(levels, pi)
    assert e.value.series == "cpi" and e.value.missing == [str(levels.index[-1])]
    gap = levels.copy()
    gap.iloc[10, 2] = np.nan                                                         # one fund misses a month
    with pytest.raises(A.DataGap) as e:
        A.estimate(gap, pd.Series(0.006, index=levels.index))
    assert e.value.series == "returns" and str(levels.index[10]) in e.value.missing


def test_window_ends_at_the_last_month_with_cpi_and_reports_newer_returns():
    """R2: the latest 24 complete common months of returns AND CPI; newer fund months wait for CPI."""
    levels = _levels(n=27)
    pi = pd.Series(0.006, index=levels.index[:-2])                                   # CPI lags two months
    window = A.levels_window(levels, required=pi)
    assert str(window.index[-1]) == str(levels.index[-3]) and len(window) == A.HISTORY_MONTHS + 1
    assert A.latest_return_month(levels) == str(levels.index[-1])
    A.estimate(window, pi)                                                           # computes: CPI covers the window


NONE_OPEN = (False,) * 4                         # no private manager open to the saver


@pytest.mark.parametrize("objective", A.OBJECTIVES)
def test_no_private_manager_100pct_nbk_is_tested_by_the_usual_filters(objective):
    r = A.select(EST, SHOCKS, USD, 100, objective, None, NONE_OPEN)
    assert r["status"] == "FEASIBLE" and r["candidates"] == 1 and r["weights"] == [1.0, 0.0, 0.0, 0.0, 0.0]
    limit = A.select(EST, SHOCKS, USD, 100, objective, 5, NONE_OPEN)                 # NBK worst stress −10%
    assert limit["status"] == "INFEASIBLE" and limit["breach"] == ["loss_limit"] and limit["candidates"] == 1
    floor = A.select(EST_MIXED, SHOCKS, USD, 100, objective, None, NONE_OPEN)        # NBK real mean < 0
    assert floor["status"] == "INFEASIBLE" and floor["breach"] == ["real_floor"]


def test_no_private_manager_below_100pct_is_refused_before_the_weight_grid(monkeypatch):
    assert A.select(EST, SHOCKS, USD, 25, "return", None)["candidates"] == len(A.GRID) == 1771
    monkeypatch.setattr(A, "GRID", None)                                             # any use of the grid fails
    for nbrk in (75, 50, 25, 0):
        r = A.select(EST, SHOCKS, USD, nbrk, "return", None, NONE_OPEN)
        assert r["status"] == "INFEASIBLE" and r["action"] == "DO_NOTHING" and r["breach"] == ["no_manager"]
        assert r["candidates"] == 0 and r["weights"] is None and r["private_weights"] is None
    res = A.calculate(EST, DEMO, inputs(nbrk=25), CCY, FX_SHOCK, RULE, NONE_OPEN)
    assert res["breach"] == ["no_manager"] and res["months"] == [] and res["targets"] is None
    assert [c["breach"] for c in res["cards"]] == [[]] + [["no_manager"]] * 4      # 100% card still assessed
    assert res["comparisons"]["no_floor"]["breach"] == ["no_manager"]
    assert res["comparisons"]["benchmark"]["weights"] == [1.0, 0.0, 0.0, 0.0, 0.0]


def test_a_manager_closed_by_age_gets_no_weight():
    allowed = (True, True, True, False)                  # Alatau City Invest over its age limit
    for objective in A.OBJECTIVES:
        r = A.select(EST, SHOCKS, USD, 25, objective, None, allowed)
        assert r["private_weights"][3] == 0 and r["weights"][4] == 0
    eq = A.select(EST, SHOCKS, USD, 0, "equal", None, allowed)["private_weights"]
    assert sorted(eq[:3]) == pytest.approx([0.30, 0.35, 0.35])   # closest to 1/3 each on the 5-point grid


def test_profile_and_one_year_of_contributions():
    res = calc(inputs())
    p = res["profile"]
    assert p["years_to_retirement"] == 33 and p["horizon_months"] == 24
    assert p["contributions_12m"] == 300_000 and p["contributions_to_capital"] == pytest.approx(1.0)
    assert p["contribution_after_growth"] == pytest.approx(30_000)
    assert p["example_after_fall"] == pytest.approx(270_000)
    ex = {e["limit"]: e for e in p["limit_examples"]}               # 300 000 ₸ savings
    assert sorted(ex) == [0, 5, 10, 20]
    assert ex[0]["loss"] == 0 and ex[0]["after"] == pytest.approx(300_000)
    assert ex[5]["loss"] == pytest.approx(15_000) and ex[5]["after"] == pytest.approx(285_000)
    assert ex[20]["loss"] == pytest.approx(60_000) and ex[20]["after"] == pytest.approx(240_000)
    year = res["year"]
    assert year["months"] == 12 and year["contributions"] == pytest.approx(300_000)
    # new OPV go to NBK, so after a year the NBK share is above its 50% target and a transfer restores it
    assert year["weights_now"][0] > 0.5 and year["transfer"] > 0
    assert res["contributions"] == pytest.approx(12 * 25_000 + 12 * 30_000)
    assert len(res["months"]) == 24 and [c["nbrk"] for c in res["cards"]] == [100, 75, 50, 25, 0]


OPV_RULE = {"rate": 0.10, "income_cap_mzp": 50, "min_wage": 85_000}


def test_opv_cap_is_10pct_of_50_minimum_wages():
    assert A.opv_cap(OPV_RULE) == pytest.approx(425_000)        # 0.10 × 50 × 85 000 ₸


def test_opv_growth_is_capped_at_the_legal_maximum():
    """400 000 ₸ + 20% from month 13 = 480 000 ₸ > 425 000 ₸: months 13–24 are credited 425 000 ₸."""
    cap = A.opv_cap(OPV_RULE)
    assert A.contribution_schedule(400_000, 20, 13, 24, cap) == [400_000] * 12 + [pytest.approx(425_000)] * 12
    res = A.calculate(EST, DEMO, inputs(contribution=400_000), CCY, FX_SHOCK, RULE, cap=cap)
    p = res["profile"]
    assert p["contribution_after_growth"] == pytest.approx(425_000) and p["growth_capped"]
    assert p["contribution_cap"] == pytest.approx(425_000)
    assert res["contributions"] == pytest.approx(12 * 400_000 + 12 * 425_000)
    # below the cap nothing changes
    assert A.calculate(EST, DEMO, inputs(), CCY, FX_SHOCK, RULE, cap=cap)["contributions"] == pytest.approx(
        12 * 25_000 + 12 * 30_000)


def test_projection_stops_at_retirement():
    res = calc(inputs(age=62))
    assert res["profile"]["horizon_months"] == 12 and len(res["months"]) == 12
    res = calc(inputs(age=60, sex="female"))
    assert res["profile"]["horizon_months"] == 12


# ------------------------------------------------------------------------------------------- currency

REAL_CCY = {"NBRK": {"as_of": "2026-10-01", "shares": {"KZT": 0.588641, "USD": 0.411322, "GBP": 0.000037}},
            "BCC": {"as_of": "2026-10-01", "shares": {"KZT": 0.821329, "USD": 0.178671}},
            "ALATAU": {"as_of": "2026-10-01", "shares": {"KZT": 0.613195, "USD": 0.382159, "EUR": 0.004646}}}


def test_client_currency_structure_is_the_weighted_sum():
    """Request step 1: 50% NBK + 50% BCC -> USD = 0.5·41.13% + 0.5·17.87% = 29.50%; KZT and others likewise."""
    w = [0.5, 0, 0, 0.5, 0]
    cur = A.client_currency(w, REAL_CCY, 300_000)
    shares = {c["code"]: c["share"] for c in cur["currencies"]}
    assert cur["complete"] and cur["as_of"] == "2026-10-01"
    assert shares["USD"] == pytest.approx(0.5 * 0.411322 + 0.5 * 0.178671)
    assert shares["KZT"] == pytest.approx(0.5 * 0.588641 + 0.5 * 0.821329)
    assert shares["GBP"] == pytest.approx(0.5 * 0.000037) and "EUR" not in shares     # Alatau not held
    usd = next(c for c in cur["currencies"] if c["code"] == "USD")
    assert usd["by_fund"] == pytest.approx({"NBRK": 0.205661, "BCC": 0.0893355})
    assert sum(c["amount"] for c in cur["currencies"]) == pytest.approx(300_000)


def test_fx_effect_example():
    """Request step 2: 300 000 ₸, USD 29.5%, USD/KZT −10% -> 88 500 ₸ in dollars, −8 850 ₸, 291 150 ₸."""
    fx = A.fx_effect(300_000, 0.295, -0.10)
    assert fx["usd_value"] == pytest.approx(88_500)
    assert fx["effect"] == pytest.approx(-8_850) and fx["after"] == pytest.approx(291_150)
    assert A.fx_effect(300_000, 0.295, 0)["effect"] == 0


def test_missing_currency_data_or_two_dates_is_reported():
    w = [0.5, 0, 0, 0.25, 0.25]
    no_alatau = {k: v for k, v in REAL_CCY.items() if k != "ALATAU"}
    cur = A.client_currency(w, no_alatau, 1_000)
    assert not cur["complete"] and cur["missing"] == ["ALATAU"] and cur["currencies"] == []
    other_date = {**REAL_CCY, "BCC": {**REAL_CCY["BCC"], "as_of": "2026-09-01"}}
    cur = A.client_currency(w, other_date, 1_000)
    assert not cur["complete"] and cur["dates"] == ["2026-09-01", "2026-10-01"]
    assert A.client_currency([1, 0, 0, 0, 0], no_alatau, 1_000)["complete"]          # Alatau not held: fine


def test_currency_stress_needs_every_fund_on_one_reporting_date():
    """R2: the stress of every candidate uses all five structures, which must share one reporting date."""
    assert A.usd_vector(CCY) == pytest.approx(USD)
    other_date = {**CCY, "BCC": {**CCY["BCC"], "as_of": "2026-09-01"}}
    with pytest.raises(A.DataGap) as e:
        A.usd_vector(other_date)
    assert e.value.series == "currency_date" and e.value.missing == ["2026-09-01", "2026-10-01"]
    with pytest.raises(A.DataGap) as e:
        A.usd_vector({k: v for k, v in CCY.items() if k != "ALATAU"})
    assert e.value.series == "currency" and e.value.missing == ["ALATAU"]


def test_fx_stress_is_the_5th_percentile_of_monthly_changes():
    """Request step 3: s_t = K_t / K_{t−1} − 1; the stress is the 5th percentile (numpy linear interpolation)."""
    months = pd.period_range("2020-01", periods=41, freq="M")
    changes = np.linspace(-0.08, 0.12, 40)                        # 40 known monthly changes
    rates = pd.Series(500 * np.cumprod(np.r_[1, 1 + changes]), index=months)
    fx = A.fx_stress(rates, percentile=5, horizon_months=1)
    assert fx["shock"] == pytest.approx(np.percentile(changes, 5))
    assert fx["observations"] == 40 and fx["start"] == "2020-02" and fx["worst"] == pytest.approx(-0.08)
    assert A.fx_stress(pd.Series([500.0, 460.0] * 13, index=pd.period_range("2020-01", periods=26, freq="M")))[
        "shock"] == pytest.approx(-0.08)                                  # 500 -> 460 ₸ per USD = −8%


def test_fx_stress_on_the_approved_reference_period_only():
    """R7: only the changes inside the reference period count; a gap in the official series -> no value."""
    months = pd.period_range("2020-01", periods=41, freq="M")
    changes = np.linspace(-0.08, 0.12, 40)
    rates = pd.Series(500 * np.cumprod(np.r_[1, 1 + changes]), index=months)
    fx = A.fx_stress(rates, start="2020-06", end="2022-05")            # 24 changes: indexes 4..27
    assert fx["observations"] == 24 and fx["start"] == "2020-06" and fx["end"] == "2022-05"
    assert fx["shock"] == pytest.approx(np.percentile(changes[4:28], 5))
    with pytest.raises(ValueError, match="does not cover"):
        A.fx_stress(rates, start="2020-06", end="2023-12")              # the series ends in 2023-05
    with pytest.raises(A.DataGap, match="does not cover") as e:
        A.fx_stress(rates.drop(pd.Period("2021-01", "M")), start="2020-06", end="2022-05")
    assert e.value.series == "usd_kzt" and e.value.missing == ["2021-01", "2021-02"]   # both changes need 2021-01
    with pytest.raises(A.DataGap) as e:                     # the rate before the period: no two-month change
        A.fx_stress(rates.drop(pd.Period("2020-05", "M")), start="2020-06", end="2022-05")
    assert e.value.missing == ["2020-06"]


def test_the_fx_stress_scenario_uses_the_same_usd_shares():
    """Strategy and Portfolio use one currency source: S_FX = d_USD × s_stress for the chosen portfolio."""
    res = calc(inputs(nbrk=50, objective="parity"))
    usd = next(c["share"] for c in res["currency"]["currencies"] if c["code"] == "USD")
    assert usd == pytest.approx(res["usd_share"])
    assert res["stresses"]["fx_down"] == pytest.approx(usd * FX_SHOCK)
    assert res["fx"]["effect"] == pytest.approx(300_000 * usd * -0.10)


# ------------------------------------------------------------------------------------------- API

needs_data = pytest.mark.skipif(not (config.RAW_DIR / "nbk_base_rate.json").exists(), reason="no data snapshot")


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    import app
    return TestClient(app.app)


BODY = dict(age=30, sex="male", amount=300_000, contribution=25_000, contribution_growth=20, growth_from_month=13,
            nbrk=25, objective="parity", limit=None)


@needs_data
def test_api_uses_official_enpf_data(client):
    d = client.post("/api/advisor", json=BODY).json()
    assert d["history"]["months"] == 24 and d["usd_as_of"]
    assert d["history"]["covariance"] == "ledoit_wolf" and 0 <= d["history"]["shrinkage"] <= 1
    assert len(d["cards"]) == 5 and d["excluded"] == []
    assert d["status"] == "FEASIBLE" and d["real_mean"] >= 0
    assert sum(d["weights"]) == pytest.approx(1.0) and d["weights"][0] == pytest.approx(0.25)
    assert 0 < d["usd_share"] < 1
    assert d["history"]["latest_return_month"] >= d["history"]["end"]


@pytest.fixture
def app_module():
    """The app module with a fresh input cache before and after the test (tests patch its data)."""
    import app
    app._advisor_inputs.cache_clear()
    yield app
    app._advisor_inputs.cache_clear()


def _no_private_open(app_module, monkeypatch):
    real = app_module.eligibility

    def closed(age, sex, on_date):
        out = real(age, sex, on_date)
        return {**out, "statuses": {k: ({**s, "allocatable": False} if k in A.PRIVATE else s)
                                    for k, s in out["statuses"].items()}}
    monkeypatch.setattr(app_module, "eligibility", closed)


@needs_data
def test_api_no_private_manager_100pct_nbk_is_assessed(client, app_module, monkeypatch):
    _no_private_open(app_module, monkeypatch)
    d = client.post("/api/advisor", json={**BODY, "nbrk": 100, "objective": "variance"}).json()
    assert d["candidates"] == 1 and len(d["excluded"]) == len(A.PRIVATE)
    # on the snapshot NBK's historical real mean is below 0, so the usual filter gives Do Nothing
    assert d["status"] == "INFEASIBLE" and d["breach"] == ["real_floor"]


@needs_data
def test_api_no_private_manager_below_100pct_is_do_nothing(client, app_module, monkeypatch):
    _no_private_open(app_module, monkeypatch)
    d = client.post("/api/advisor", json={**BODY, "nbrk": 25}).json()
    assert d["status"] == "INFEASIBLE" and d["action"] == "DO_NOTHING" and d["breach"] == ["no_manager"]
    assert d["candidates"] == 0 and d["weights"] is None and d["months"] == []
    assert len(d["excluded"]) == len(A.PRIVATE)


@needs_data
@pytest.mark.parametrize("series, patch", [
    ("cpi", lambda app: ("metrics", "inflation", lambda real: lambda cpi: real(cpi).drop(pd.Period("2025-08", "M")))),
    ("usd_kzt", lambda app: ("enpf", "load_usd_kzt",
                             lambda real: lambda: (lambda s, i: (s.drop(pd.Period("2023-08", "M")), i))(*real()))),
    ("currency_date", lambda app: ("advisor", "fund_currencies", lambda real: lambda comp: {
        **real(comp), "BCC": {**real(comp)["BCC"], "as_of": "2026-09-01"}})),
])
def test_api_missing_data_is_data_missing_not_infeasible(client, app_module, monkeypatch, series, patch):
    module, name, wrap = patch(app_module)
    target = getattr(app_module, module)
    monkeypatch.setattr(target, name, wrap(getattr(target, name)))
    r = client.post("/api/advisor", json=BODY)
    assert r.status_code == 503
    det = r.json()["detail"]
    assert det["status"] == "DATA_MISSING" and det["code"] == "data_missing" and det["series"] == series
    assert det["missing"] and "status" not in r.json()                       # no INFEASIBLE / Do Nothing
    assert client.get("/api/advisor/scenarios.xlsx").status_code == 503


@needs_data
def test_api_window_follows_cpi_and_reports_newer_returns(client, app_module, monkeypatch):
    full = client.post("/api/advisor", json=BODY).json()["history"]
    app_module._advisor_inputs.cache_clear()
    real = app_module.metrics.inflation
    end = pd.Period(full["end"], "M")
    monkeypatch.setattr(app_module.metrics, "inflation", lambda cpi: real(cpi).drop(end))     # CPI lags a month
    h = client.post("/api/advisor", json=BODY).json()["history"]
    assert h["end"] == str(end - 1) and h["start"] == str(pd.Period(full["start"], "M") - 1)
    assert h["latest_return_month"] == full["latest_return_month"] > h["end"]


@needs_data
@pytest.mark.parametrize("objective", A.OBJECTIVES)
def test_api_real_floor_and_do_nothing(client, objective):
    """Every result either meets wᵀμ_real ≥ 0 or is Infeasible / Do Nothing without weights (R4, R8);
    100% NBK is reported in every case, and it is feasible exactly when NBK's own real mean is ≥ 0."""
    for nbrk in (100, 75, 50, 25, 0):
        d = client.post("/api/advisor", json={**BODY, "nbrk": nbrk, "objective": objective}).json()
        bench = d["comparisons"]["benchmark"]
        assert bench["weights"][0] == 1.0
        if d["status"] == "FEASIBLE":
            assert d["real_mean"] >= 0 and d["action"] == "TRANSFER" and d["weights"][0] == pytest.approx(nbrk / 100)
        else:
            assert d["action"] == "DO_NOTHING" and d["weights"] is None and d["initial"] is None
            assert "real_floor" in d["breach"] and d["months"] == []
        if nbrk == 100:
            assert (d["status"] == "FEASIBLE") == (bench["real_mean"] >= 0)
        card = next(c for c in d["cards"] if c["nbrk"] == nbrk)
        assert card["status"] == d["status"]


@needs_data
@pytest.mark.parametrize("age, sex", [(63, "male"), (61, "female"), (70, "male")])
def test_api_refuses_at_retirement_age(client, age, sex):
    r = client.post("/api/advisor", json={**BODY, "age": age, "sex": sex})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "retirement_age"


@needs_data
def test_api_opv_cap_from_pension_rules(client):
    cap = client.get("/api/meta").json()["opv_rule"]["max_contribution"]
    assert cap == pytest.approx(425_000)                        # pension_rules.yaml: 10% × 50 × 85 000 ₸
    assert client.post("/api/advisor", json={**BODY, "contribution": cap}).status_code == 200
    r = client.post("/api/advisor", json={**BODY, "contribution": cap + 1})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "opv_cap"


@needs_data
def test_api_last_ages_before_retirement(client):
    for age, sex in [(62, "male"), (60, "female")]:
        d = client.post("/api/advisor", json={**BODY, "age": age, "sex": sex}).json()
        assert d["profile"]["horizon_months"] == 12
        assert [x["key"] for x in d["excluded"]] == ["ALATAU"]          # register: men < 60, women < 58
        assert d["weights"][A.FUNDS.index("ALATAU")] == 0


@needs_data
def test_api_requires_sex(client):
    assert client.post("/api/advisor", json={**BODY, "sex": "unspecified"}).status_code == 422


@needs_data
def test_api_currency_equals_the_portfolios_page(client):
    """The currency row of the Portfolios page and the Strategy tab use the same unrounded shares."""
    page = client.get("/api/composition").json()["funds"]
    for nbrk in (25, 0):
        d = client.post("/api/advisor", json={**BODY, "nbrk": nbrk, "objective": "equal"}).json()
        cur = d["currency"]
        assert cur["complete"] and cur["as_of"] == page["NBRK"]["currency_as_of"]
        for fund, shares in cur["fund_shares"].items():
            assert shares == {c["code"]: c["share"] for c in page[fund]["currency"]}
        expected = {}
        for i, fund in enumerate(d["funds"]):
            for c in page[fund]["currency"]:
                expected[c["code"]] = expected.get(c["code"], 0.0) + d["weights"][i] * c["share"]
        got = {c["code"]: c["share"] for c in cur["currencies"]}
        assert got == pytest.approx({k: v for k, v in expected.items() if k in got})
        assert d["usd_share"] == pytest.approx(got["USD"])


@needs_data
def test_api_fx_slider_and_historical_stress(client):
    d = client.post("/api/advisor", json={**BODY, "fx_change": 0}).json()
    assert d["fx"]["effect"] == 0 and d["fx"]["after"] == pytest.approx(BODY["amount"])
    fx = d["fx_stress"]
    # rule card R7: month-ends 2021-03 – 2026-08 of the official NBK rate, 65 monthly changes, PERCENTILE.INC
    assert fx["percentile"] == 5 and fx["horizon_months"] == 1
    assert fx["start"] == "2021-04" and fx["end"] == "2026-08" and fx["observations"] == 65
    from pfe.data import enpf
    rates, _ = enpf.load_usd_kzt()
    s = (rates / rates.shift(1) - 1).loc[pd.Period("2021-04", "M"):pd.Period("2026-08", "M")]
    assert fx["shock"] == pytest.approx(np.percentile(s.to_numpy(), 5)) and fx["worst"] <= fx["shock"] < 0
    assert d["stresses"]["fx_down"] == pytest.approx(d["usd_share"] * fx["shock"])
    for card in d["cards"]:                                  # block 02 cards use the same shock
        if card["status"] == "FEASIBLE":
            assert card["stresses"]["fx_down"] == pytest.approx(card["usd_share"] * fx["shock"])
    assert client.post("/api/advisor", json={k: v for k, v in BODY.items()}).json()["fx"]["change"] == -0.10  # R7 default


@needs_data
def test_usd_kzt_snapshot_is_month_end_and_complete():
    from pfe.data import enpf
    s, info = enpf.load_usd_kzt()
    assert info["first_month"] == "2015-08" and s["2015-08"] == pytest.approx(237.66)   # rate on 01.09.2015
    assert not enpf.missing_months(s)


@needs_data
def test_excel_scenarios(client):
    r = client.get("/api/advisor/scenarios.xlsx")
    assert r.status_code == 200 and r.content[:2] == b"PK"


# ---------------------------------------------------------------- review 2026-12-03: universe, start date, default

def test_outside_universe_flags_a_register_manager_ready_for_the_rule_card():
    out = A.outside_universe(["NBRK", "HF", "CENTRAS", "BCC", "ALATAU", "TANSAR", "NEW"], {"TANSAR": 6, "NEW": 30})
    assert out == [{"key": "TANSAR", "months": 6, "ready": False}, {"key": "NEW", "months": 30, "ready": True}]


@needs_data
def test_rule_card_universe_matches_the_register():
    """FUNDS (rule card R2 / R7) are all in the register and open; an open register manager outside FUNDS must
    have less than 24 months of returns. When this fails, the TEAM extends R2 and the R7 stress table."""
    from pfe.data import registry
    open_ipms = registry.strategy_universe(config.STRATEGY["exclude_status"])
    assert set(A.FUNDS) <= set(open_ipms)
    import app
    app._advisor_inputs.cache_clear()
    d = app._advisor_inputs(app.enpf.snapshot_signature())[3]
    ready = [x["key"] for x in d["outside_universe"] if x["ready"]]
    assert not ready, f"{ready} now have ≥ 24 months of returns: the team must add them to RULE_CARD_ADVISOR R2/R7"


@needs_data
def test_api_projection_starts_this_month_and_default_objective(client):
    from datetime import date
    d = client.post("/api/advisor", json={k: v for k, v in BODY.items() if k != "objective"}).json()
    assert d["objective"] == "variance"
    if d["status"] == "FEASIBLE" and d["months"]:
        assert d["months"][0]["month"] == date.today().strftime("%Y-%m")
    assert [x["key"] for x in d["history"]["outside_universe"]] == ["TANSAR"]
