"""Every number in docs/dossier/DOSSIER.md's generated blocks equals the evidence files (Final D3)."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def script():
    spec = importlib.util.spec_from_file_location("dossier_numbers", ROOT / "scripts" / "dossier_numbers.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_dossier_and_result_card_numbers_match_the_evidence_files():
    mod = script()
    values = mod.blocks()
    for path in mod.FILES:
        text = path.read_text(encoding="utf-8")
        new, missing = mod.render(text, values)
        assert not missing, (path.name, missing)
        assert mod.BLOCK.search(text), f"{path.name} has no generated block"
        assert new == text, f"{path.name}: run python scripts/dossier_numbers.py --write"


def test_a_typed_number_inside_a_block_is_caught():
    mod = script()
    text = mod.DOSSIER.read_text(encoding="utf-8").replace("Break-even cost:", "Break-even cost: 9.99% —", 1)
    assert mod.render(text, mod.blocks())[0] != text
