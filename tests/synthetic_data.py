"""
SYNTHETIC_TEST_DATA — made-up monthly returns used ONLY by the tests and by the annex workbook
(scripts/make_annex.py → annex/ga1_hand_verification.xlsx). They are NOT market data and are
never shown in the product (GA1 brief: synthetic data only inside tests, and labelled).

Every value is a decimal monthly return (0.02 = +2% in the month). Short and round on purpose,
so that each expected value can also be checked by hand.
"""

SYNTHETIC_TEST_DATA = {
    # 3 months — cumulative return, CAGR, drawdown by hand: W = 110, 104.5, 106.59
    "hand_3m": [0.10, -0.05, 0.02],
    # 5 months with a fall, a partial recovery and a second, smaller fall: W = 110, 88, 92.4, 101.64, 91.476
    "drawdown_5m": [0.10, -0.20, 0.05, 0.10, -0.10],
    # 2 months that fall straight away: the starting value 100 counts as the peak
    "drawdown_from_start": [-0.10, 0.05],
    # 6 months of +1%: 12-month CAGR = 1.01^12 - 1
    "flat_1pct_6m": [0.01] * 6,
    # 12 months: "manager" r, "benchmark" b and a constant deposit rate rf (monthly)
    "r_12m": [0.02, -0.01, 0.03, 0.01, -0.02, 0.04, 0.00, 0.01, -0.03, 0.02, 0.01, 0.02],
    "b_12m": [0.01, 0.00, 0.02, 0.01, -0.01, 0.02, 0.01, 0.00, -0.01, 0.01, 0.01, 0.01],
    "rf_12m": [0.005] * 12,
}

# Expected values (12 decimals), computed independently of pfe with exact fractions.
# Used by tests/test_core.py (tolerance 1e-6) and written next to the Excel formulas in the annex.
EXPECTED = {
    "cumulative_hand_3m": 0.065900000000,
    "cagr_hand_3m": 0.290820484715,
    "cagr_flat_1pct_6m": 0.126825030132,
    "cagr_r_12m": 0.102219792075,
    "sample_sd_r_12m": 0.020375267241,
    "annual_vol_r_12m": 0.070581996159,
    "mdd_drawdown_5m": -0.200000000000,
    "mdd_drawdown_from_start": -0.100000000000,
    "sharpe_r_12m": 0.566716757483,
    "sharpe_se_sr05_n60": 0.449536798642,
    "sortino_r_12m": 0.872871560944,
    "m2_alpha_r_vs_b": -0.000668093013,
    "m2_level_r_vs_b": 0.079331906987,
    "real_return_2pct_1pct": 0.009900990099,
    "monthly_rf_12pct": 0.009488792935,
}
