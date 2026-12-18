"""Operate the 1-Kbit Tiny Binary CNN storage and software inference workflow."""
import argparse
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from chiptest.applications.image_storage.workflow import now
from chiptest.applications.tiny_cnn.hardware import execute
from chiptest.applications.tiny_cnn.model import Model, export_digital
from chiptest.applications.tiny_cnn.report import infer
from chiptest.applications.tiny_cnn.settings import Settings, resolve
from chiptest.parameters.loader import load_recipe
from chiptest.parameters.resolver import parameters_toml


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("command", choices=["export", "plan", "program", "read", "infer", "evaluate"])
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    for key in ("recipe", "config-dir", "digital", "currents", "dataset", "image",
                "reference-record", "simulated-state"):
        parser.add_argument(f"--{key}", type=Path)
    parser.add_argument("--reference-current", type=float)
    parser.add_argument("--source", choices=["ideal", "simulated", "measured"], default="ideal")
    mapping = parser.add_mutually_exclusive_group()
    mapping.add_argument("--mapping", type=Path)
    mapping.add_argument("--row-order", action="store_true")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--simulate", action="store_true")
    modes.add_argument("--hardware", action="store_true")
    for key in ("full-array", "confirm-reviewed-wiring", "confirm-reviewed-parameters"):
        parser.add_argument(f"--{key}", action="store_true")
    defaults = asdict(Settings())
    for name, default in defaults.items():
        parser.add_argument("--" + name.replace("_", "-"), type=type(default))
    args = parser.parse_args(argv)
    command, output = args.command, args.output
    try:
        if command == "export":
            export_digital(args.model_dir, output)
            return 0
        if command in {"program", "read"} and not (args.simulate or args.hardware):
            raise ValueError("Select --simulate or --hardware for program/read; use plan for offline checks")
        if args.hardware and args.simulated_state:
            raise ValueError("Hardware runs cannot use simulated state")
        model = Model(args.model_dir)
        settings = resolve(load_recipe(args.recipe) if args.recipe else {},
                           {name: getattr(args, name) for name in defaults if getattr(args, name) is not None})
        output.mkdir(parents=True, exist_ok=False)
        record = {"tiny_cnn": asdict(settings)}
        (output / "resolved_parameters.toml").write_text(parameters_toml(record), encoding="utf-8")
        mode = ("hardware" if args.hardware else "simulate") if command in {"program", "read"} else "offline"
        metadata = dict(command=command, mode=mode, model_dir=str(args.model_dir.resolve()),
                        parameters=record, started_at=now(), status="running",
                        config_dir=str(args.config_dir) if args.config_dir else None,
                        coordinate_source=str(args.mapping) if args.mapping else ("row_order" if args.row_order else None),
                        full_array=args.full_array, reviewed_wiring=args.confirm_reviewed_wiring,
                        reviewed_parameters=args.confirm_reviewed_parameters,
                        simulated_state=str(args.simulated_state) if args.simulated_state else None)
        meta_path = output / "metadata.json"
        meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        try:
            okay = (infer(command, model, args, output, metadata) if command in {"infer", "evaluate"}
                    else execute(command, model, settings, args, output, metadata))
            if command == "read" and (output / "current_matrix.csv").is_file():
                metadata["current_sha256"] = hashlib.sha256((output / "current_matrix.csv").read_bytes()).hexdigest()
            metadata["status"] = "pass" if okay else "failed"
        except BaseException as exc:
            metadata.update(status="failed", failure=str(exc))
            raise
        finally:
            metadata["finished_at"] = now()
            meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        print(json.dumps(metadata, indent=2))
        return int(not okay)
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        parser.exit(2, f"Tiny CNN: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
