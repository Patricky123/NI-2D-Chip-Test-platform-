"""Safe-by-default command line entry point."""
import argparse
import json
from dataclasses import fields
from pathlib import Path
from chiptest.parameters.loader import load_recipe
from chiptest.parameters.models import IDVGParameters, ISPPParameters
from chiptest.parameters.resolver import parameter_record, resolve_parameters
from chiptest.parameters.validator import validate_hardware
from chiptest.workflow.runner import plan, run_batch


def main(argv=None):
    parser = argparse.ArgumentParser(description="ChipTest V0.1 (default: offline validation)", allow_abbrev=False)
    parser.add_argument("--config-dir", type=Path, required=True)
    parser.add_argument("--device", type=int, action="append", help="Select device ID (repeatable)")
    parser.add_argument("--programming", action="store_true", help="Validate/enable ISPP in selected mode")
    parser.add_argument("--recipe", type=Path)
    parser.add_argument("--dry-run", action="store_true", help="Preview parameters and routes without connecting")
    for model in (IDVGParameters, ISPPParameters):
        for field in fields(model):
            flag = "--" + field.name.replace("_", "-")
            if field.name == "target":
                parser.add_argument(flag, type=float, action="append", help="Target threshold in V (repeatable)")
            elif field.name == "sweep_mode":
                parser.add_argument(flag, choices=("single", "dual"))
            else:
                parser.add_argument(flag, type=int if field.type is int else float)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--simulate", action="store_true")
    modes.add_argument("--execute-hardware", action="store_true")
    parser.add_argument("--confirm-reviewed-wiring", action="store_true")
    parser.add_argument("--output", type=Path, help="New, nonexistent output directory")
    args = parser.parse_args(argv)
    try:
        idvg = explicit_settings(args, IDVGParameters)
        ispp = explicit_settings(args, ISPPParameters)
        parameters = resolve_parameters(
            load_recipe(args.recipe) if args.recipe else None,
            idvg_overrides=idvg, ispp_overrides=ispp, programming=args.programming,
        )
        programming = parameters.ispp is not None
        if args.execute_hardware:
            validate_hardware(parameters)
        if args.dry_run or not (args.simulate or args.execute_hardware):
            routes = plan(args.config_dir, args.device, programming)
            preview = {"parameters": parameter_record(parameters), "routes": routes}
            print(json.dumps(preview if args.dry_run or args.recipe or idvg or ispp else routes,
                             indent=2, ensure_ascii=False))
            return 0
        if not args.output:
            parser.error("--output is required to run a test")
        if args.execute_hardware and not args.confirm_reviewed_wiring:
            parser.error("Real hardware requires --confirm-reviewed-wiring after lab review")
        if args.execute_hardware and not args.device:
            parser.error("Select real hardware devices explicitly with --device")
        if args.simulate:
            import matplotlib
            matplotlib.use("Agg")
        rows = run_batch(args.config_dir, args.output, mode="simulate" if args.simulate else "hardware",
                         device_ids=args.device, parameters=parameters)
        print(json.dumps(rows, indent=2, ensure_ascii=False))
        return 0 if rows and all(row["status"] in {"pass", "skipped"} for row in rows) else 1
    except (OSError, ValueError, KeyError, RuntimeError, StopIteration) as exc:
        parser.exit(2, f"ChipTest error: {exc}\n")


def explicit_settings(args, model):
    return {
        field.name: value
        for field in fields(model)
        if (value := getattr(args, field.name)) is not None
    }


if __name__ == "__main__":
    raise SystemExit(main())
