"""Safe-by-default command line entry point."""
import argparse
import json
from pathlib import Path
from chiptest.workflow.runner import plan, run_batch


def main(argv=None):
    parser = argparse.ArgumentParser(description="ChipTest V0.1 (default: offline validation)")
    parser.add_argument("--config-dir", type=Path, required=True)
    parser.add_argument("--device", type=int, action="append", help="Select device ID (repeatable)")
    parser.add_argument("--programming", action="store_true", help="Validate/enable ISPP in selected mode")
    parser.add_argument("--target", type=float, action="append")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--simulate", action="store_true")
    modes.add_argument("--execute-hardware", action="store_true")
    parser.add_argument("--confirm-reviewed-wiring", action="store_true")
    parser.add_argument("--output", type=Path, help="New, nonexistent output directory")
    args = parser.parse_args(argv)
    try:
        if not (args.simulate or args.execute_hardware):
            print(json.dumps(plan(args.config_dir, args.device, args.programming), indent=2, ensure_ascii=False))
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
                         programming=args.programming, device_ids=args.device, targets=args.target or [1.0])
        print(json.dumps(rows, indent=2, ensure_ascii=False))
        return 0 if rows and all(row["status"] in {"pass", "skipped"} for row in rows) else 1
    except (OSError, ValueError, KeyError, RuntimeError, StopIteration) as exc:
        parser.exit(2, f"ChipTest error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
