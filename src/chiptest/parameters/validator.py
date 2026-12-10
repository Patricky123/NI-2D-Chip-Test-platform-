"""Validate experiment settings before creating output or loading drivers."""
from dataclasses import asdict, replace
from math import isfinite

from .defaults import IDVG_DEFAULTS, ISPP_DEFAULTS

# Existing positive pulse clamp. Kept separate from recipe/default settings.
POSITIVE_PULSE_MIN = 0.5
POSITIVE_PULSE_MAX = 12.0


def validate_settings(values, defaults, section):
    for name, value in values.items():
        label = f"{section}.{name}"
        if name not in defaults:
            raise ValueError(f"Unknown parameter {label}")
        if name == "target":
            targets = value if isinstance(value, (list, tuple)) else (value,)
            if not targets or any(not is_number(target) or target == 0 for target in targets):
                raise ValueError(f"{label} requires finite nonzero voltages")
            if len({f"{target:.1f}" for target in targets}) != len(targets):
                raise ValueError("Targets collide in legacy one-decimal directory names")
        elif name == "sweep_mode":
            if value not in ("single", "dual"):
                raise ValueError(f"{label} must be single or dual")
        elif type(defaults[name]) is int:
            minimum = 1 if name in {"max_cycles", "number_of_samples"} else 2
            if type(value) is not int or value < minimum:
                raise ValueError(f"{label} must be an integer >= {minimum}")
        elif not is_number(value):
            raise ValueError(f"{label} must be a finite number")
        elif name in {"settling_time", "screening_current"} and value < 0:
            raise ValueError(f"{label} must be nonnegative")
        elif name in {"target_current", "reduction_voltage", "voltage_step", "vt_tolerance", "pulse_width"} and value <= 0:
            raise ValueError(f"{label} must be positive")
        elif name == "base_voltage" and not POSITIVE_PULSE_MIN <= value <= POSITIVE_PULSE_MAX:
            raise ValueError(f"{label} must be within the existing 0.5–12 V positive pulse clamp")


def is_number(value):
    try:
        return type(value) in (int, float) and isfinite(value)
    except OverflowError:
        return False


def validate_resolved_parameters(parameters):
    validate_settings(asdict(parameters.idvg), asdict(IDVG_DEFAULTS), "idvg")
    if parameters.ispp:
        validate_settings(asdict(parameters.ispp), asdict(ISPP_DEFAULTS), "ispp")
    validate_ranges(parameters)


def validate_ranges(parameters):
    idvg, ispp = parameters.idvg, parameters.ispp
    if idvg.vg_start == idvg.vg_stop:
        raise ValueError("IDVG sweep endpoints must differ")
    if ispp and ispp.verify_vg_start == ispp.verify_vg_stop:
        raise ValueError("ISPP verify sweep endpoints must differ")


def validate_hardware(parameters):
    # Preserve the existing reviewed-wiring entry point. New settings require lab validation.
    if parameters.idvg != IDVG_DEFAULTS:
        raise ValueError("Custom IDVG settings require supervised hardware acceptance; use simulation")
    if parameters.ispp and parameters.ispp != replace(ISPP_DEFAULTS, target=parameters.ispp.target):
        raise ValueError("Custom ISPP settings require supervised hardware acceptance; use simulation")
