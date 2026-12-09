# Changelog

## 0.1.0 — Initial structural migration (hardware acceptance pending)
- Migrated all ArrayTester and DeviceTester methods by responsibility, with a compatibility facade.
- Preserved original script and legacy result CSV/plot filenames; reworked session cleanup and main entrypoint.
- Added explicit hardware authorization, offline preflight, synthetic NI-shaped driver, run metadata and input snapshots.
- Replaced unreachable mapping-overwrite error handler with read-only input policy and run summary. Screening skips are recorded without renaming folders.
- Default command is offline validation; programming is opt-in. Existing scientific parameters and algorithms retained, with limitations recorded in docs/known_issues.md.
- Added repository management documents and offline CI.
