# Validation results — V0.1

Performed in an isolated Linux Python environment, with no physical instruments and no NI driver runtime. Only synthetic test data was used. The original script was not executed.

- `python -m pytest -q`: **11 passed in 4.62 s**.
- Offline mapping preflight completed for the example configuration, including programming path checks.
- Synthetic CLI ISPP: device 0, target 1.0 V, reported pass; CSV and PNG output produced.
- Integration tests exercised two sequential synthetic targets (1.0 and 1.5 V), IDVG forward/backward 102 samples, screening, threshold interpolation, missing/duplicate mapping errors, duplicate selection, leakage cleanup, cleanup failure, sample hardware rejection and config snapshot / output overwrite prevention.
- The source baseline is byte-identical to the uploaded original. All migrated Python files parse successfully.

Limitations: these tests exercise selected software paths, not every legacy branch. Mock behavior is not a semiconductor model; no waveform, actual physical routing, NI driver version compatibility, or hardware safety was verified. GitHub Actions is configured but not executed on GitHub. See known_issues.md for the required laboratory and scientific reviews.

Original SHA-256: `aba5a19caeb538c01ef0b241f49037e90711700c79f7a0360d6c64c67f94a106`.
