"""
scripts/bootstrap_sensitivity.py: block length 6 reproduces the Compare screen's M² intervals exactly
(same window, draws, seed, level and Holm family); other block lengths change only the resampling.
"""

import importlib.util
from pathlib import Path

import pytest

from pfe import config
from pfe.core import views
from pfe.data import enpf, registry

ROOT = Path(__file__).resolve().parents[1]
needs_data = pytest.mark.skipif(not (config.RAW_DIR / "nbk_base_rate.json").exists(), reason="no data snapshot")


def script():
    spec = importlib.util.spec_from_file_location("bootstrap_sensitivity", ROOT / "scripts" / "bootstrap_sensitivity.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@needs_data
def test_block_6_equals_the_compare_screen():
    rows = script().rows()
    frame, *_ = enpf.build_monthly_dataset()
    managers = [k for k in registry.manager_keys() if k != config.BENCHMARK]
    boot = {"block": config.BOOTSTRAP_BLOCK, "draws": config.BOOTSTRAP_DRAWS, "seed": config.BOOTSTRAP_SEED,
            "level": config.CONFIDENCE}
    screen = views.overview(frame, None, managers, config.BENCHMARK, config.WINDOW_PRESETS[config.DEFAULT_WINDOW],
                            "nominal", 1.0, enpf.CPI_COL, enpf.RF_COL, boot)["m2_all"]
    six = [r for r in rows if r["block"] == config.BOOTSTRAP_BLOCK]
    assert six
    for r in six:
        s = screen[r["manager"]]
        assert (r["m2"], r["lo"], r["hi"], r["p_holm"]) == pytest.approx((s["point"], s["lo"], s["hi"], s["p_holm"]), abs=1e-12)
        assert r["months"] >= 24


@needs_data
def test_every_block_length_uses_the_same_point_estimate():
    rows = script().rows()
    by = {}
    for r in rows:
        by.setdefault(r["manager"], set()).add(round(r["m2"], 12))
    assert all(len(v) == 1 for v in by.values())
    assert {r["block"] for r in rows} == {1, 3, 6, 12}
