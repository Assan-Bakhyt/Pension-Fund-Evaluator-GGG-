"""
pfe/core/eligibility.py — CORE LAYER: can this saver transfer savings to this manager today? (product v3 §3)

Pure functions: registry entity + age + sex + date in, status out. Only rules written in
config/ipm_registry.yaml (with a source) are applied; nothing is assumed.
No minimum-sufficiency threshold: never checked (config/pension_rules.yaml: transfer_up_to_100pct).

Statuses, strongest first:
  closed_to_new_transfers  the register says the manager accepts no new transfers since `status_since`
  unavailable_age          age >= the limit for the given sex
  depends_on_sex           sex not given and the age is between the female and the male limit
  age_unknown              the manager has an age limit and no age was entered yet
  unknown_restriction      the register marks a restriction the team has not read in full (age_limits: TODO)
  no_data                  no return series for the manager (it is not plotted)
  available
"""

from datetime import date

SEXES = ("male", "female", "unspecified")
STATUSES = ("available", "unavailable_age", "depends_on_sex", "age_unknown", "closed_to_new_transfers",
            "unknown_restriction", "no_data")
# Statuses that can never receive a weight in a mix
LOCKED = {"unavailable_age", "closed_to_new_transfers", "no_data"}


def _as_date(x) -> date:
    return x if isinstance(x, date) else date.fromisoformat(str(x))


def eligibility(entity: dict, age: int | None, sex: str, on_date, has_data: bool = True) -> dict:
    """
    -> {status, reason (English, filled from the registry), params (for translated templates),
        source, as_of, verified, allocatable}
    """
    if sex not in SEXES:
        raise ValueError(f"sex must be one of {SEXES}")
    if age is not None and not 0 <= age <= 120:
        raise ValueError("age out of range")
    on = _as_date(on_date)
    out = {"source": entity.get("source"), "as_of": entity.get("as_of"), "verified": bool(entity.get("verified")),
           "params": {}}

    def done(status: str, reason: str, **params) -> dict:
        out.update(status=status, reason=reason, allocatable=status not in LOCKED)
        out["params"].update(params)
        return out

    if entity["transfer_status"] == "always_available":
        return done("available", "Savings stay here unless transferred.")

    since = entity.get("status_since")
    if entity["transfer_status"] == "closed_to_new_transfers" and (since is None or on >= _as_date(since)):
        return done("closed_to_new_transfers", entity["status_note"].strip(), since=str(since))

    lim = entity.get("age_limits")
    if lim == "TODO":
        return done("unknown_restriction", "Check restrictions on enpf.kz")
    if lim:
        m, f = int(lim["male_max_age_exclusive"]), int(lim["female_max_age_exclusive"])
        out.update(source=lim.get("source"), as_of=lim.get("as_of"))
        rule = f"Transfers allowed only for men under {m} and women under {f}."
        if age is None:
            return done("age_unknown", f"Enter your age. {rule}", male=m, female=f)
        limit = {"male": m, "female": f}.get(sex)
        if limit is None:                                # sex not given
            if age >= max(m, f):
                return done("unavailable_age", rule, male=m, female=f)
            if age >= min(m, f):
                return done("depends_on_sex",
                            f"At {age}: available to men (limit {m}), not to women (limit {f})." if m > f else
                            f"At {age}: available to women (limit {f}), not to men (limit {m}).", male=m, female=f, age=age)
        elif age >= limit:
            return done("unavailable_age", rule, male=m, female=f)

    if not has_data:
        return done("no_data", "No return data")
    return done("available", "Available to you")


def eligibility_all(entities: list[dict], age: int | None, sex: str, on_date, data_keys: set) -> dict:
    """Every entity's status plus the one-line summary counts (05 §3.3)."""
    rows = {e["data_key"]: eligibility(e, age, sex, on_date, e["data_key"] in data_keys) for e in entities}
    ipm = [e["data_key"] for e in entities if e["kind"] == "ipm"]
    count = lambda s: sum(rows[k]["status"] == s for k in ipm)
    return {"on_date": str(_as_date(on_date)), "age": age, "sex": sex, "statuses": rows,
            "summary": {"managers": len(ipm), "available": count("available"),
                        "unavailable_age": count("unavailable_age"), "closed": count("closed_to_new_transfers"),
                        "depends_on_sex": count("depends_on_sex"), "age_unknown": count("age_unknown"),
                        "unknown_restriction": count("unknown_restriction"), "no_data": count("no_data")}}
