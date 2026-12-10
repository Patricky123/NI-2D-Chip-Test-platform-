"""Fixed-bias current read using the existing DC routing and SMU sessions."""
from math import isfinite


def read_currents(tester, vg, vd, settling_time):
    if not tester.configure_switch_for_measurement():
        raise RuntimeError("DC routing failed")
    channels = {}
    for role, voltage in (
        ("gate_dcpower", vg), ("drain_dcpower", vd),
        ("off_gate_dcpower1", tester.off_gate_voltage),
        ("off_gate_dcpower2", tester.off_gate_voltage),
    ):
        config = tester.instrument_config[role]
        session = tester._get_dcpower_session(config["resource"])
        channels[role] = session.channels[config["channel"]]
        channels[role].voltage_level = voltage
        session.output_enabled = True
    source = tester._get_dcpower_session("PXIe-4163")
    source.channels[19].voltage_level = 0.1
    source.output_enabled = True
    tester.wait(settling_time)
    kind = tester.drivers.nidcpower.MeasurementTypes.CURRENT
    gate = channels["gate_dcpower"].measure(kind)
    tester.check_gate_current(gate)
    drain = channels["drain_dcpower"].measure(kind)
    if not isfinite(gate) or not isfinite(drain):
        raise ValueError("Nonfinite read current")
    return drain, gate
