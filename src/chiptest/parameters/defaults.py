"""Defaults for the existing batch workflow."""
from .models import IDVGParameters, ISPPParameters

SINGLE_SETTLING_TIME = 0.01
DUAL_SETTLING_TIME = 0.1
VERIFY_DUAL_POINTS = 50

IDVG_DEFAULTS = IDVGParameters(
    vg_start=-4.0,
    vg_stop=4.0,
    vd=0.5,
    points=51,
    sweep_mode="dual",
    settling_time=DUAL_SETTLING_TIME,
    target_current=1e-7,
    screening_current=100e-9,
)
ISPP_DEFAULTS = ISPPParameters(
    target=(1.0,),
    base_voltage=9.0,
    reduction_voltage=6.0,
    voltage_step=0.2,
    vt_tolerance=0.05,
    pulse_width=2e-7,
    max_cycles=1,
    verify_vg_start=-2.0,
    verify_vg_stop=2.0,
    verify_points=101,
)
