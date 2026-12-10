# AGENTS.md — ChipTest development contract

## Scope and architecture
This repository is a research chip-level characterization platform, currently V0.1. Read README.md, docs/architecture.md, docs/known_issues.md, docs/hardware_wiring.md and docs/roadmap.md before changing hardware or scientific logic. Read docs/migration_map.csv when modifying migrated code. Do not change legacy/array test.py: it is a byte-for-byte source baseline.

## Safety and data integrity
- Never connect to physical instruments, execute hardware mode, enable real outputs, or alter physical wiring without explicit lab authorization and supervised validation. Use only the synthetic mock driver in CI and Codex sessions.
- Do not invent a missing physical route. Instrument-to-switch keys include BOTH channel and matrix. Preserve independently routed BL and WL AWG signals. Reject conflicts before execution.
- Do not silently change voltage, compliance, source bias, pulse timing, trigger, switch sequence, selected/unselected line bias, threshold or screening method. Propose a reviewable change with rationale and tests. Hardware changes need separate lab acceptance.
- No automatic reroute or reconnection after leakage, shutdown failure, or unknown unsafe state. Do not suppress failed cleanup. Never overwrite input mapping CSVs, prior outputs, raw measurements or confidential data.
- A mock run is not a real measurement. Never present synthetic data as experimental results; preserve metadata and mode labels. Distinguish offline tests, simulation, and real-hardware validation.

## Parameter configuration
- Resolve experimental settings in `parameters/` using CLI > TOML recipe > defaults. Reject unknown keys and invalid inputs before loading drivers, and save resolved settings with each run.
- Keep wiring and hardware limits separate from recipe parameters. Use dry-run and mock simulation for changes to physical settings. The nominal pulse width is a software wait request. Hardware timing and custom physical settings require supervised lab acceptance.

## Module boundaries
- chip/: addresses and chip topology; routing/: mapping, route resolution and execution.
- hardware/: NI adapters/session ownership. Only this layer and migrated transitional controller/operations may use vendor calls; move direct vendor calls behind small interfaces in future reviewed PRs.
- operations/: reusable electrical primitives; measurements/: test methods (IDVG, ISPP; future Vref/RBER/disturb).
- analysis/: offline calculations, no driver dependencies; visualization/: offline plotting; storage/: schema, output and metadata; workflow/: orchestration; app/: entrypoints only.
- V0.1 uses explicit compatibility mixins with DeviceTester; do not introduce circular imports or duplicate migrated algorithms. Gradually replace shared state with typed inputs/results and composition.
- Never claim Page/Block functionality, RBER, Vref optimization, retention or endurance is implemented until it has defined semantics and tests. A cell-state error rate is not necessarily RBER.

## Development workflow
1. Inspect source and tests. For a substantial change, state scope, compatibility and planned validation.
2. Implement in a focused branch; preserve old CSV columns/filenames or document a versioned migration.
3. Run `python -m pytest` and `python -m chiptest --config-dir configs/example --programming`. Use new output paths for simulated integration runs.
4. Add negative tests for missing mapping, unsafe state, cleanup and measurement errors where relevant. Do not use real instrument tests in automated CI.
5. Update README, architecture, known issues, changelog and migration map as applicable. Report actual tests, failures and limitations in PR.
6. Do not directly push main, commit secrets, private wiring, measured datasets, outputs or virtual environments. Review diffs and require human approval before merge.
