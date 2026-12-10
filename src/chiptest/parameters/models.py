"""Resolved measurement settings, expressed in volts, amperes and seconds."""
from dataclasses import dataclass


@dataclass(frozen=True)
class IDVGParameters:
    vg_start: float
    vg_stop: float
    vd: float
    points: int
    sweep_mode: str
    settling_time: float
    target_current: float
    screening_current: float


@dataclass(frozen=True)
class ISPPParameters:
    target: tuple[float, ...]
    base_voltage: float
    reduction_voltage: float
    voltage_step: float
    vt_tolerance: float
    pulse_width: float
    max_cycles: int
    verify_vg_start: float
    verify_vg_stop: float
    verify_points: int
    number_of_samples: int = 128000


@dataclass(frozen=True)
class MeasurementParameters:
    idvg: IDVGParameters
    ispp: ISPPParameters | None = None
