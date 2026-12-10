"""Standalone offline-first image storage entry point."""
import argparse
import json
from dataclasses import asdict
from pathlib import Path

from chiptest.applications.image_storage.parameters import ImageParameters, resolve
from chiptest.applications.image_storage.workflow import prepare, run
from chiptest.parameters.loader import load_recipe


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--config-dir", type=Path, required=True)
    parser.add_argument("--recipe", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--log-current", action="store_true")
    parser.add_argument("--confirm-reviewed-wiring", action="store_true")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--dry-run", action="store_true", help="Validate parameters and routes offline")
    modes.add_argument("--simulate", action="store_true")
    modes.add_argument("--execute-hardware", action="store_true")
    for name, default in asdict(ImageParameters()).items():
        flag = "--" + name.replace("_", "-")
        if isinstance(default, bool):
            parser.add_argument(flag, action=argparse.BooleanOptionalAction, default=None)
        else:
            parser.add_argument(flag, type=type(default))
    args = parser.parse_args(argv)
    overrides = {name: getattr(args, name) for name in asdict(ImageParameters())
                 if getattr(args, name) is not None}
    try:
        params = resolve(load_recipe(args.recipe) if args.recipe else {}, overrides)
        image = Path(params.image)
        if args.recipe and "image" not in overrides and not image.is_absolute():
            image = args.recipe.parent / image
        if not (args.simulate or args.execute_hardware):
            _, _, _, mapped, _, pulse = prepare(params, image, args.config_dir)
            print(json.dumps(dict(parameters=asdict(params), mapped=len(mapped), program=len(pulse)), indent=2))
            return 0
        if not args.output:
            parser.error("--output is required for execution")
        if args.execute_hardware and not args.confirm_reviewed_wiring:
            parser.error("Hardware requires --confirm-reviewed-wiring after supervised lab review")
        print(json.dumps(asdict(params), indent=2), flush=True)
        summary, unsafe = run(params, image, args.config_dir, args.output,
                              "simulate" if args.simulate else "hardware", args.log_current,
                              reviewed_wiring=args.confirm_reviewed_wiring)
        print(json.dumps(summary, indent=2))
        return int(unsafe or bool(summary["read_failed"] or summary["programming_failed"]))
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        parser.exit(2, f"ChipTest image storage: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
