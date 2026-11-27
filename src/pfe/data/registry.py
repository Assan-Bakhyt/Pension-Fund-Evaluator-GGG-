"""
pfe/data/registry.py — reads config/ipm_registry.yaml and config/pension_rules.yaml (product v3).

The registry is the single source of truth for which managers exist, their display names, colours,
legal status and age limits. A malformed registry stops the app with a clear message (never guessed).
"""

import functools
import re
from pathlib import Path

import yaml

from pfe import config
from pfe.data.validate import DataValidationError

KINDS = {"benchmark", "ipm"}
TRANSFER_STATUSES = {"always_available", "open", "closed_to_new_transfers"}
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
REQUIRED = ("id", "data_key", "display_name", "kind", "colour", "colour_dark", "transfer_status", "verified")
FACT_REQUIRED = ("id", "statement", "source", "as_of", "applied", "verified")


def _read_yaml(path: Path) -> dict:
    if not path.exists():
        raise DataValidationError(f"{path.name}: file missing ({path})")
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def validate_registry(reg: dict) -> dict:
    """Integrity checks (05 §8.2); returns the registry unchanged or raises DataValidationError."""
    ents = reg.get("entities") or []
    if not ents:
        raise DataValidationError("ipm_registry.yaml: no entities")
    for key in ("registry_as_of", "registry_source", "scenario_colour", "scenario_colour_dark"):
        if not reg.get(key):
            raise DataValidationError(f"ipm_registry.yaml: '{key}' missing")
    for e in ents:
        missing = [k for k in REQUIRED if e.get(k) is None]
        if missing:
            raise DataValidationError(f"ipm_registry.yaml: entity {e.get('id')!r} misses {missing}")
        if e["kind"] not in KINDS:
            raise DataValidationError(f"ipm_registry.yaml: {e['id']}: kind must be one of {sorted(KINDS)}")
        if e["transfer_status"] not in TRANSFER_STATUSES:
            raise DataValidationError(f"ipm_registry.yaml: {e['id']}: transfer_status must be one of {sorted(TRANSFER_STATUSES)}")
        if e["transfer_status"] == "closed_to_new_transfers" and not (e.get("status_since") and e.get("status_note")
                                                                       and e.get("source")):
            raise DataValidationError(f"ipm_registry.yaml: {e['id']}: a closed manager needs status_since, status_note and source")
        if e.get("logo") and not (config.ROOT / "frontend" / "public" / e["logo"]).is_file():
            raise DataValidationError(f"ipm_registry.yaml: {e['id']}: logo file frontend/public/{e['logo']} not found")
        lim = e.get("age_limits")
        if lim not in (None, "TODO"):
            for k in ("male_max_age_exclusive", "female_max_age_exclusive", "source", "as_of"):
                if lim.get(k) is None:
                    raise DataValidationError(f"ipm_registry.yaml: {e['id']}: age_limits.{k} missing")
    for colour_key in ("colour", "colour_dark"):
        cols = [e[colour_key] for e in ents] + [reg["scenario_colour" if colour_key == "colour" else "scenario_colour_dark"]]
        bad = [c for c in cols if not HEX.match(str(c))]
        if bad:
            raise DataValidationError(f"ipm_registry.yaml: invalid hex {colour_key}: {bad}")
        if len({c.upper() for c in cols}) != len(cols):
            raise DataValidationError(f"ipm_registry.yaml: {colour_key} values must be unique")
    for field in ("id", "data_key"):
        vals = [e[field] for e in ents]
        if len(set(vals)) != len(vals):
            raise DataValidationError(f"ipm_registry.yaml: duplicate {field}")
    if sum(e["kind"] == "benchmark" for e in ents) != 1:
        raise DataValidationError("ipm_registry.yaml: exactly one benchmark entity required")
    return reg


def validate_rules(rules: dict) -> dict:
    facts = rules.get("facts") or []
    for f in facts:
        missing = [k for k in FACT_REQUIRED if f.get(k) in (None, "")]
        if missing:
            raise DataValidationError(f"pension_rules.yaml: fact {f.get('id')!r} misses {missing}")
    ids = [f["id"] for f in facts]
    if len(set(ids)) != len(ids):
        raise DataValidationError("pension_rules.yaml: duplicate fact id")
    return rules


@functools.lru_cache(maxsize=4)
def _load(path: str, mtime: float) -> dict:
    return validate_registry(_read_yaml(Path(path)))


@functools.lru_cache(maxsize=4)
def _load_rules(path: str, mtime: float) -> dict:
    return validate_rules(_read_yaml(Path(path)))


def load_registry(path: Path | None = None) -> dict:
    path = Path(path or config.REGISTRY_PATH)
    return _load(str(path), path.stat().st_mtime if path.exists() else 0.0)


def load_rules(path: Path | None = None) -> dict:
    path = Path(path or config.PENSION_RULES_PATH)
    return _load_rules(str(path), path.stat().st_mtime if path.exists() else 0.0)


def entities(reg: dict | None = None) -> list[dict]:
    return list((reg or load_registry())["entities"])


def benchmark_key(reg: dict | None = None) -> str:
    return next(e["data_key"] for e in entities(reg) if e["kind"] == "benchmark")


def manager_keys(reg: dict | None = None) -> list[str]:
    """Data keys of every IPM in the register, in register order."""
    return [e["data_key"] for e in entities(reg) if e["kind"] == "ipm"]


def strategy_universe(exclude_status, reg: dict | None = None) -> list[str]:
    """Funds the strategy B1 may hold: the benchmark plus every IPM whose register status is not excluded
    (Halyk Global Markets: closed to new transfers). Short histories are excluded later, by the data (min history)."""
    return [benchmark_key(reg)] + [e["data_key"] for e in entities(reg)
                                   if e["kind"] == "ipm" and e["transfer_status"] not in exclude_status]


def labels(reg: dict | None = None) -> dict:
    return {e["data_key"]: e["display_name"] for e in entities(reg)}


def fact(fact_id: str, rules: dict | None = None) -> dict:
    return next(f for f in (rules or load_rules())["facts"] if f["id"] == fact_id)
