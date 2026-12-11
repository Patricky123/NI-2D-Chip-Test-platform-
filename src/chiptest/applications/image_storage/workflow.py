"""Preflight, program selected cells, then read all mapped cells."""
import json
import shutil
from dataclasses import asdict, replace
from datetime import datetime, timezone

from chiptest.device import DeviceTester
from chiptest.hardware.drivers.mock import load_mock_drivers
from chiptest.operations.read import read_currents
from chiptest.parameters.defaults import IDVG_DEFAULTS, ISPP_DEFAULTS
from chiptest.parameters.models import MeasurementParameters
from chiptest.parameters.resolver import parameters_toml
from chiptest.workflow.runner import CONFIG_NAMES, plan

from .analysis import analyze
from .mapping import map_pixels
from .preprocessing import prepare_image
from .storage import write_csv, write_matrix
from .visualization import binary_map, current_map


def now():
    return datetime.now(timezone.utc).isoformat()


def prepare(params, image, config):
    original, bits = prepare_image(image, params.threshold, params.invert)
    mapping = map_pixels(bits, config / "device_info.csv")
    mapped = [row for row in mapping if row["device_id"] is not None]
    dc = plan(config, [row["device_id"] for row in mapped]) if mapped else []
    targets = [row["device_id"] for row in mapped if row["target"]]
    pulse = plan(config, targets, programming=True) if targets else []
    return original, bits, mapping, mapped, dc, {cfg["device_id"]: cfg for cfg in pulse}


def program(tester, params):
    if not tester.configure_switch_for_programming():
        raise RuntimeError("Pulse routing failed")
    for _ in range(params.pulse_count):
        gate, drain, *channels = tester.configure_waveform_generator(params.polarity == "positive")
        if gate is None or drain is None or not tester.generate_program_pulse(*channels):
            raise RuntimeError("Programming pulse failed")


def operate(cfg, drivers, params, working_dir, simulated, programming):
    settings = replace(ISPP_DEFAULTS, base_voltage=params.program_voltage,
                       reduction_voltage=params.program_voltage, pulse_width=params.pulse_width,
                       number_of_samples=params.number_of_samples)
    options = {"wait": lambda _: None} if simulated else {}
    tester = DeviceTester(cfg, str(working_dir), drivers=drivers,
                          parameters=MeasurementParameters(IDVG_DEFAULTS, settings), **options)
    result = None
    errors = []
    try:
        if not tester.connect_all_instruments(programming=programming):
            raise RuntimeError("Instrument connection failed")
        if programming:
            program(tester, params)
        else:
            result = read_currents(tester, params.read_vg, params.read_vd, params.read_wait)
    except Exception as exc:
        errors.append(str(exc))
    finally:
        try:
            tester.close_all_instruments()
        except Exception as exc:
            errors.append(str(exc))
    unsafe = bool(tester.safety_fault or tester.cleanup_errors)
    # Preserve a finite measurement even when its subsequent cleanup fails.
    return result, "; ".join(errors), unsafe


def run(params, image, config, output, mode, logarithmic=False, *, reviewed_wiring=False):
    if mode not in {"simulate", "hardware"}:
        raise ValueError("Explicit execution mode required")
    if mode == "hardware" and not reviewed_wiring:
        raise ValueError("Hardware requires confirmed reviewed wiring")
    if mode == "hardware" and (config / "SIMULATED_ONLY.txt").exists():
        raise ValueError("Synthetic wiring cannot be used on hardware")
    prepare(params, image, config)
    output.mkdir(parents=True, exist_ok=False)
    raw, processed, figures, snapshot = (
        output / name for name in ("raw", "processed", "figures", "config_snapshot")
    )
    for directory in (raw, processed, figures, snapshot):
        directory.mkdir()
    for name in CONFIG_NAMES:
        shutil.copyfile(config / name, snapshot / name)
    marker = "SIMULATED_ONLY.txt"
    if (config / marker).is_file():
        shutil.copyfile(config / marker, snapshot / marker)
    if mode == "hardware" and (snapshot / "SIMULATED_ONLY.txt").exists():
        raise ValueError("Synthetic wiring cannot be used on hardware")
    original, bits, mapping, mapped, dc, pulse = prepare(params, image, snapshot)
    original.save(raw / "original_image.png")
    write_matrix(raw / "target_bits.csv", bits)
    write_matrix(processed / "target_image.csv", bits)
    write_csv(raw / "pixel_device_mapping.csv", list(mapping[0]), mapping)
    binary_map(figures / "target_image.png", bits)
    record = {"image_storage": asdict(params)}
    (output / "resolved_parameters.toml").write_text(parameters_toml(record), encoding="utf-8")
    metadata = dict(mode=mode, simulated=mode == "simulate", started_at=now(),
                    current_log_scale=logarithmic, resolved_parameters=record,
                    off_gate_bias={cfg["device_id"]: cfg["off_gate_voltage"] for cfg in dc})
    metadata_path = output / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    simulated = mode == "simulate"
    if simulated:
        drivers = {cfg["device_id"]: load_mock_drivers(cfg) for cfg in dc}
    else:
        from chiptest.hardware.drivers.ni import load_ni_drivers
        hardware = load_ni_drivers()
        drivers = dict.fromkeys((cfg["device_id"] for cfg in dc), hardware)

    program_rows, read_rows = [], []
    program_fields = [*mapping[0], "voltage", "polarity", "pulse_width", "pulse_count",
                      "number_of_samples", "status", "error", "timestamp"]
    read_fields = [*mapping[0], "drain_current", "gate_current", "vg", "vd", "off_gate_voltage",
                   "settling_time", "status", "error", "timestamp"]
    program_path, read_path = raw / "programming_log.csv", raw / "read_results.csv"
    write_csv(program_path, program_fields, [])
    write_csv(read_path, read_fields, [])
    unsafe = False
    for row in mapped:
        device_id = row["device_id"]
        status, error = "skipped_zero", ""
        if row["target"]:
            if unsafe:
                status, error = "unattempted", "Batch halted for instrument safety"
            else:
                _, error, unsafe = operate(pulse[device_id], drivers[device_id], params, raw, simulated, True)
                status = "failed" if error else "pass"
        entry = dict(row, voltage=params.program_voltage, polarity=params.polarity,
                     pulse_width=params.pulse_width, pulse_count=params.pulse_count,
                     number_of_samples=params.number_of_samples, status=status, error=error, timestamp=now())
        program_rows.append(entry)
        write_csv(program_path, program_fields, [entry], append=True)

    for row, cfg in zip(mapped, dc):
        if unsafe:
            break
        result, error, unsafe = operate(cfg, drivers[row["device_id"]], params, raw, simulated, False)
        drain, gate = result if result is not None else (float("nan"), float("nan"))
        entry = dict(row, drain_current=drain, gate_current=gate, vg=params.read_vg,
                     vd=params.read_vd, off_gate_voltage=cfg["off_gate_voltage"],
                     settling_time=params.read_wait, status="pass" if result is not None else "failed",
                     error=error, timestamp=now())
        read_rows.append(entry)
        write_csv(read_path, read_fields, [entry], append=True)

    current, readout, errors, summary = analyze(
        bits, mapping, program_rows, read_rows, params.current_threshold, params.decision,
    )
    for name, matrix in (("current_matrix", current), ("readout_bits", readout), ("error_bit_map", errors)):
        write_matrix(processed / f"{name}.csv", matrix)
    write_csv(processed / "rber_summary.csv", list(summary), [summary])
    binary_map(figures / "readout_image.png", readout)
    binary_map(figures / "error_map.png", errors)
    current_map(figures / "current_map.png", current, logarithmic)
    metadata.update(finished_at=now(), safety_halt=unsafe, summary=summary)
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return summary, unsafe
