"""
Sensitivity of the Compare screen's M² intervals to the bootstrap block length (dossier D3/D6 appendix).

  python scripts/bootstrap_sensitivity.py          # -> annex/bootstrap_sensitivity.csv

Same window (default preset, ENPF/NBK window as on the GA1 Compare screen), draws, seed, confidence level and Holm
family as the screen; only the block length changes: 1 (i.i.d.), 3, 6 (the screen, DECISIONS #20) and 12 months.
Managers with fewer than 24 months in the window are left out. Reads only the offline snapshot data/raw/.
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pfe import config  # noqa: E402
from pfe.core import views  # noqa: E402
from pfe.data import enpf, registry  # noqa: E402

BLOCKS = [1, 3, 6, 12]
OUT = config.ROOT / "annex" / "bootstrap_sensitivity.csv"


def rows() -> list:
    frame, *_ = enpf.build_monthly_dataset()
    managers = [k for k in registry.manager_keys() if k != config.BENCHMARK]
    rets = views.monthly_returns(frame, [config.BENCHMARK] + managers, enpf.CPI_COL, enpf.RF_COL)
    start, end, _ = views._window(rets, None, config.BENCHMARK, config.WINDOW_PRESETS[config.DEFAULT_WINDOW])
    return views.m2_block_sensitivity(rets, managers, config.BENCHMARK, start, end, BLOCKS, config.BOOTSTRAP_DRAWS,
                                      config.BOOTSTRAP_SEED, config.CONFIDENCE)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    df = pd.DataFrame(rows())
    OUT.parent.mkdir(exist_ok=True)
    df.to_csv(OUT, index=False, float_format="%.6f")
    wide = df.pivot(index="manager", columns="block", values="distinguishable")
    print(f"window {df['window_start'].iloc[0]} – {df['window_end'].iloc[0]}; written {OUT.relative_to(config.ROOT)}")
    print("distinguishable after Holm, by block length:\n" + wide.to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
