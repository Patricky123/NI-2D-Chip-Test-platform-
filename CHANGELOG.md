# Changelog

## Unreleased

- Added the standalone 1-Kbit Tiny Binary CNN app for differential weight storage, fixed-bias current reads and NumPy inference.

- Added configurable IDVG and ISPP settings with TOML recipes and explicit CLI overrides.
- Added offline parameter and route preview, terminal parameter reporting, and TOML and JSON run records.
- Kept the existing batch defaults and hardware limits. Pulse width configures the software wait request.

## 0.1.0 — Initial structural migration (hardware acceptance pending)
- Migrated all ArrayTester and DeviceTester methods by responsibility, with a compatibility facade.
- Preserved original script and legacy result CSV/plot filenames; reworked session cleanup and main entrypoint.
- Added explicit hardware authorization, offline preflight, synthetic NI-shaped driver, run metadata and input snapshots.
- Replaced unreachable mapping-overwrite error handler with read-only input policy and run summary. Screening skips are recorded without renaming folders.
- Default command is offline validation; programming is opt-in. Existing scientific parameters and algorithms retained, with limitations recorded in docs/known_issues.md.
- Added repository management documents and offline CI.
