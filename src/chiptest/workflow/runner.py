"""Batch orchestrator; the device compatibility layer retains legacy test methods."""
import csv
import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from chiptest.chip.model import ArrayTester
from chiptest.parameters.defaults import ISPP_DEFAULTS
from chiptest.parameters.resolver import parameter_record, parameters_toml, resolve_parameters
from chiptest.parameters.validator import validate_hardware, validate_resolved_parameters
from chiptest.routing.validator import validate_config
from chiptest.workflow.screening import passes_screening

CONFIG_NAMES = ("device_info.csv", "port_switch_map.csv", "instrument_switch_map.csv")


def plan(config_dir, device_ids=None, programming=False):
    config_dir = Path(config_dir)
    array = ArrayTester(*(str(config_dir / name) for name in CONFIG_NAMES))
    available = array.get_all_device_ids()
    if not available or len(available) != len(set(available)):
        raise ValueError("Device list is empty or contains duplicate IDs")
    selected = available if device_ids is None else device_ids
    if len(selected) != len(set(selected)) or not set(selected) <= set(available):
        raise ValueError("Unknown or duplicate selected device IDs")
    return [validate_config(array.get_device_test_config(i), programming=programming) for i in selected]


def run_batch(config_dir, output_dir, *, mode, programming=False, device_ids=None, targets=ISPP_DEFAULTS.target, parameters=None):
    if mode not in {"simulate", "hardware"}:
        raise ValueError("Explicit mode required")
    if parameters is None:
        parameters = resolve_parameters(
            programming=programming,
            ispp_overrides={"target": targets} if programming else None,
        )
    else:
        validate_resolved_parameters(parameters)
    idvg, ispp = parameters.idvg, parameters.ispp
    programming = ispp is not None
    targets = ispp.target if ispp else ISPP_DEFAULTS.target
    config_dir, output_dir = Path(config_dir), Path(output_dir)
    configs = plan(config_dir, device_ids, programming)
    if mode == "hardware" and (config_dir / "SIMULATED_ONLY.txt").exists():
        raise ValueError("Synthetic sample wiring cannot be used for hardware")
    if mode == "hardware":
        validate_hardware(parameters)
    record = parameter_record(parameters)
    resolved_toml = parameters_toml(record)
    print(f"Resolved measurement parameters:\n{resolved_toml}", flush=True)
    from chiptest.device import DeviceTester
    from chiptest.hardware.drivers.mock import load_mock_drivers
    from chiptest.hardware.drivers.ni import load_ni_drivers
    output_dir.mkdir(parents=True, exist_ok=False)
    snapshot = output_dir / "config_snapshot"
    snapshot.mkdir()
    hashes = {}
    for name in CONFIG_NAMES:
        shutil.copyfile(config_dir / name, snapshot / name)
        hashes[name] = hashlib.sha256((snapshot / name).read_bytes()).hexdigest()
    # Resolve again from the exact archived inputs, never use mutable original config during execution.
    configs = plan(snapshot, device_ids, programming)
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    metadata = dict(mode=mode, simulated=mode=="simulate", run_id=output_dir.name,
                    started_at=datetime.now(timezone.utc).isoformat(), git_commit=commit,
                    targets=list(targets), programming=programming, config_sha256=hashes,
                    device_ids=[cfg["device_id"] for cfg in configs],
                    initial_idvg=dict(start_vg=idvg.vg_start, stop_vg=idvg.vg_stop, num_points=idvg.points, vd=idvg.vd),
                    screening_min_current_A=idvg.screening_current, resolved_parameters=record,
                    ispp_verify=(dict(start_vg=ispp.verify_vg_start, stop_vg=ispp.verify_vg_stop,
                                      vd=idvg.vd, use_dual_sweep=False) if ispp else None))
    (output_dir / "resolved_parameters.toml").write_text(resolved_toml, encoding="utf-8")
    (output_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    drivers = load_ni_drivers() if mode == "hardware" else None
    rows = []
    for cfg in configs:
        tester = None
        status, detail, stop = "error", "unstarted", False
        try:
            local_drivers = drivers if mode == "hardware" else load_mock_drivers(cfg)
            kwargs = {"wait": lambda seconds: None} if mode == "simulate" else {}
            tester = DeviceTester(cfg, str(output_dir), drivers=local_drivers, parameters=parameters, **kwargs)
            if not tester.connect_all_instruments(programming=programming):
                raise RuntimeError("Instrument connection failed")
            if not tester.pre_ispp_dualsweep_test(
                start_vg=idvg.vg_start, stop_vg=idvg.vg_stop, num_points=idvg.points, vd=idvg.vd,
                sweep_mode=idvg.sweep_mode, settling_time=idvg.settling_time,
            ):
                raise RuntimeError("Pre-ISPP measurement failed")
            if not passes_screening(tester.pre_ispp_dualsweep_data, idvg.screening_current):
                status, detail = "skipped", f"screening current below {idvg.screening_current:g} A"
            elif ispp:
                results = tester.ispp_programming_multi_targets(
                    list(targets), start_vg=ispp.verify_vg_start, stop_vg=ispp.verify_vg_stop,
                    vd=idvg.vd, num_points=ispp.verify_points,
                )
                ok = len(results) == len(targets) and all(result["success"] for result in results)
                status, detail = ("pass", "all targets reached") if ok else ("fail", "one or more targets not reached")
            else:
                status, detail = "pass", "IDVG and screening completed"
        except Exception as exc:
            status, detail = "error", str(exc)
        finally:
            if tester is not None:
                try:
                    tester.close_all_instruments()
                except Exception as exc:
                    status, detail, stop = "error", str(exc), True
                if tester.safety_fault or tester.cleanup_errors:
                    status, detail, stop = "error", str(tester.safety_fault or tester.cleanup_errors), True
            rows.append(dict(device_id=cfg["device_id"], status=status, detail=detail, mode=mode))
            with (output_dir / "run_summary.csv").open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=["device_id", "status", "detail", "mode"])
                writer.writeheader(); writer.writerows(rows)
        if stop or (mode == "hardware" and status == "error"):
            break
    return rows
