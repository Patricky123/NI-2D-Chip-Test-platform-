"""Merge defaults, recipe tables and explicit overrides."""
import json
from dataclasses import asdict

from .defaults import DUAL_SETTLING_TIME, IDVG_DEFAULTS, ISPP_DEFAULTS, SINGLE_SETTLING_TIME
from .models import MeasurementParameters
from .validator import validate_ranges, validate_settings


def resolve_parameters(recipe=None, *, idvg_overrides=None, ispp_overrides=None, programming=False):
    recipe = {} if recipe is None else recipe
    if unknown := recipe.keys() - {"idvg", "ispp"}:
        raise ValueError(f"Unknown recipe sections: {', '.join(sorted(unknown))}")
    idvg = merge_section(IDVG_DEFAULTS, recipe, "idvg", idvg_overrides)
    ispp = None
    if programming or "ispp" in recipe:
        ispp = merge_section(ISPP_DEFAULTS, recipe, "ispp", ispp_overrides)
    elif ispp_overrides:
        raise ValueError("ISPP parameters require --programming or an [ispp] recipe")
    result = MeasurementParameters(idvg, ispp)
    validate_ranges(result)
    return result


def merge_section(defaults, recipe, section, overrides):
    values = asdict(defaults)
    table = recipe.get(section, {})
    if not isinstance(table, dict):
        raise ValueError(f"Recipe section {section} must be a table")
    overrides = overrides or {}
    validate_settings(table, values, section)
    validate_settings(overrides, values, section)
    values.update(table)
    values.update(overrides)
    if section == "idvg" and "settling_time" not in (table.keys() | overrides.keys()):
        values["settling_time"] = SINGLE_SETTLING_TIME if values["sweep_mode"] == "single" else DUAL_SETTLING_TIME
    if section == "ispp":
        targets = values["target"]
        values["target"] = tuple(targets) if isinstance(targets, (list, tuple)) else (targets,)
    return type(defaults)(**values)


def parameter_record(parameters):
    record = {"idvg": asdict(parameters.idvg)}
    if parameters.ispp:
        record["ispp"] = {
            **asdict(parameters.ispp),
            "target": list(parameters.ispp.target),
            "verify_vd": parameters.idvg.vd,
            "verify_sweep_mode": "single",
            "verify_settling_time": SINGLE_SETTLING_TIME,
        }
    return record


def parameters_toml(record):
    # The resolved schema contains only numbers, simple strings and numeric arrays.
    return "\n".join(
        f"[{section}]\n" + "".join(f"{key} = {json.dumps(value)}\n" for key, value in values.items())
        for section, values in record.items()
    )
