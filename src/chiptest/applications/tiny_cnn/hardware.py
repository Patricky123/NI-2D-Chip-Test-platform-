"""Physical planning, fixed-pulse programming and serialized SMU acquisition."""
import json
import shutil

import numpy as np

from chiptest.applications.image_storage.storage import write_csv, write_matrix
from chiptest.applications.image_storage.workflow import now, operate
from chiptest.hardware.drivers.mock import load_mock_drivers
from chiptest.workflow.runner import CONFIG_NAMES, plan

from .model import coord, csv_rows
from .report import figure


def route_plan(model, config, mapping_path, row_order, full_array, *, programming):
    devices = csv_rows(config / "device_info.csv")
    if row_order:
        addresses = {divmod(i, 32): int(row["device_id"]) for i, row in enumerate(devices[:1024])}
    elif mapping_path:
        rows = csv_rows(mapping_path)
        addresses = {coord(row, "row_1based", "col_1based"): int(row["device_id"]) for row in rows}
        if len(addresses) != len(rows):
            raise ValueError("Duplicate logical address in physical mapping")
    else:
        raise ValueError("Supply --mapping or explicitly confirm --row-order")
    if len(set(addresses.values())) != len(addresses):
        raise ValueError("Duplicate physical device_id in mapping")
    required = set(np.ndindex(32, 32)) if full_array else model.cells.keys()
    missing = required - addresses.keys()
    if missing:
        raise ValueError(f"Missing {len(missing)} logical cells, e.g. {sorted(missing)[:4]} (zero-based)")
    entries = []
    for address in sorted(required):
        cell = model.cells.get(address, dict(layer="", output_index="", input_index="", side="", tile="", target=""))
        entries.append(dict(row_1based=address[0]+1, col_1based=address[1]+1,
                            device_id=addresses[address], **cell))
    ids = [row["device_id"] for row in entries]
    configs = plan(config, ids)
    endpoints = [tuple((cfg["test_port_config"][role]["switch_resource"],
                        cfg["test_port_config"][role]["output_channel"]) for role in ("SL", "BL", "WL"))
                 for cfg in configs]
    if len(set(endpoints)) != len(ids):
        raise ValueError("Multiple device IDs resolve to the same SL/BL/WL route")
    if programming:
        plan(config, [row["device_id"] for row in entries if row["target"]], programming=True)
    return entries, configs


def execute(command, model, settings, args, output, metadata):
    if args.config_dir is None:
        raise ValueError("--config-dir is required")
    if args.hardware and (not args.confirm_reviewed_wiring or not args.confirm_reviewed_parameters
                          or (args.config_dir / "SIMULATED_ONLY.txt").exists()):
        raise ValueError("Hardware requires confirmed reviewed wiring, reviewed parameters and real configuration")
    if command == "program" and args.full_array:
        raise ValueError("Only the 680 weight cells have programming targets")
    if command == "program" and (settings.high_polarity not in {"positive", "negative"}
                                  or settings.low_polarity not in {"positive", "negative"}
                                  or settings.high_polarity == settings.low_polarity
                                  or settings.initial_state not in {"H", "L"}
                                  or settings.state_threshold <= 0):
        raise ValueError("Explicitly configure opposite H/L pulse polarities, initial state and state threshold")
    snapshot = output / "config_snapshot"
    snapshot.mkdir()
    for name in CONFIG_NAMES:
        shutil.copyfile(args.config_dir / name, snapshot / name)
    entries, configs = route_plan(model, snapshot, args.mapping, args.row_order, args.full_array,
                                  programming=command in {"plan", "program"})
    write_csv(output / "physical_mapping.csv", list(entries[0]), entries)
    write_matrix(output / "target_states.csv", model.target)
    if command == "plan":
        return True

    simulated = not args.hardware
    if args.hardware:
        from chiptest.hardware.drivers.ni import load_ni_drivers
        hardware = load_ni_drivers()
    drivers = {cfg["device_id"]: load_mock_drivers(cfg) if simulated else hardware for cfg in configs}
    state = {}
    if simulated and args.simulated_state:
        previous = json.loads(args.simulated_state.read_text())
        if any(previous["mapping"].get(str(row["device_id"])) != [row["row_1based"], row["col_1based"]]
               for row in entries if str(row["device_id"]) in previous["thresholds"]):
            raise ValueError("Simulated state and physical mapping differ")
        state = previous["thresholds"]
    for device_id, backend in drivers.items():
        if simulated and str(device_id) in state:
            backend.state.threshold = state[str(device_id)]

    fields = [*entries[0], "phase", "repeat", "drain_A", "gate_A", "status", "error", "timestamp",
              "polarity", "voltage", "pulse_width", "pulse_count", "number_of_samples"]
    log = output / "device_log.csv"
    write_csv(log, fields, [])
    work = output / "device_work"
    currents = np.full((32, 32), np.nan)
    okay = True

    def operation(row, config, phase, repeat=1, pulse=None):
        params = settings.pulse_settings(pulse)
        result, error, unsafe = operate(config, drivers[row["device_id"]], params, work, simulated, pulse is not None)
        drain, gate = result if result is not None else (np.nan, np.nan)
        write_csv(log, fields, [dict(row, phase=phase, repeat=repeat, drain_A=drain, gate_A=gate,
                                    status="failed" if error else "pass", error=error, timestamp=now(),
                                    polarity=pulse, voltage=params.program_voltage if pulse else None,
                                    pulse_width=params.pulse_width if pulse else None,
                                    pulse_count=params.pulse_count if pulse else None,
                                    number_of_samples=params.number_of_samples if pulse else None)], append=True)
        return result, error, unsafe

    if command == "program":
        # Qualify every initial cell before enabling any AWG outputs.
        for row, cfg in zip(entries, configs):
            result, error, unsafe = operation(row, cfg, "initial_check")
            state_matches = result is not None and (("H" if result[0] >= settings.state_threshold else "L")
                                                    == settings.initial_state)
            if error or unsafe or not state_matches:
                metadata["failure"] = f"Initial-state check failed at device {row['device_id']}"
                return False
        halted = False
        for row, cfg in zip(entries, configs):
            if halted:
                write_csv(log, fields, [dict(row, phase="program", status="unattempted",
                                             error="Previous operation halted programming", timestamp=now())], append=True)
                continue
            if row["target"] == settings.initial_state:
                write_csv(log, fields, [dict(row, phase="program", status="skipped_initial_state",
                                             timestamp=now())], append=True)
                continue
            polarity = settings.high_polarity if row["target"] == "H" else settings.low_polarity
            _, error, unsafe = operation(row, cfg, "program", pulse=polarity)
            okay &= not error
            if not error and simulated:
                threshold = settings.state_threshold
                target_current = 2 * threshold if row["target"] == "H" else threshold / 2
                drivers[row["device_id"]].state.threshold = settings.read_vg - (target_current - 1e-7) / 2e-8
            halted = unsafe or bool(args.hardware and error)
        if simulated:
            (output / "simulated_state.json").write_text(json.dumps(dict(
                thresholds={key: value.state.threshold for key, value in drivers.items()},
                mapping={str(row["device_id"]): [row["row_1based"], row["col_1based"]] for row in entries},
            )), encoding="utf-8")
    else:
        for row, cfg in zip(entries, configs):
            samples = []
            for repeat in range(1, settings.read_repeats+1):
                result, error, unsafe = operation(row, cfg, "read", repeat)
                if result is not None and not error:
                    samples.append(result[0])
                if unsafe:
                    break
            if len(samples) == settings.read_repeats:
                currents[row["row_1based"]-1, row["col_1based"]-1] = np.mean(samples)
            else:
                okay = False
            if unsafe:
                break
        write_matrix(output / "current_matrix.csv", currents)
        figure(output / "array_current.png", [currents], ["Drain current (A)"], regions=True)
    return bool(okay and not unsafe)
