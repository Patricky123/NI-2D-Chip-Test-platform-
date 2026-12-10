# Known issues and validation boundaries

## Hardware blockers — do not treat V0.1 as validated
1. Actual device_info.csv, port_switch_map.csv, instrument_switch_map.csv and wiring drawing were not uploaded. The examples are synthetic, not inferred lab wiring.
2. Source role is commented as GND, yet PXIe-4163 ch19 is hardcoded at 0.1 V; different compliance appears in DC and pulse paths. Retained to avoid unreviewed physical behavior changes.
3. Programming mode does not restore all unselected WL off-bias routes; confirm intended electrical state. Existing route transition sequence and possible shared/session-wide outputs require review. New cleanup is best-effort, not guaranteed safe.
4. AWG gain/offset, sample rate, triggers and the configurable software wait (default 200 ns) cannot establish actual pulse width. Nominal recorded voltages may differ from scope measurements. Negative pulse adjustment lacks symmetric clamping; current limits/maximum amplitudes and pulse policy need review.
5. Gate leakage threshold versus configured SMU compliance is inconsistent; review actual detection. The original check and thresholds are retained. A real hardware error or leakage stops the new batch; cleanup errors are recorded.

## Algorithm / data limitations retained for compatibility
- Legacy threshold interpolation does not guarantee bracketing; can divide by zero or return endpoint voltage when target not crossed. Legacy truthiness checks treat zero threshold as missing; CLI rejects zero targets. Fix scientifically in a separate reviewed PR with reference datasets.
- One-decimal target directory names and overwriting pre-ISPP cycle-0 data between targets are legacy behavior. CLI rejects collisions and uses a new run directory, but per-target pre-ISPP overwrites may remain inside a run; fix in V0.2 with versioned storage.
- CSV/figure write functions may return False rather than raise; legacy callers can ignore these return values. The runner reports flow results, not a guarantee that every artifact was written. File counts are verified for the tested simulated path only.
- Existing broad exception handling can hide detailed errors. No general fault-recovery logic is certified. Route validator is conservative logical validation; cannot validate physical wiring or prove topology safety.
- V0.1 compatibility mixins share state; separate typed services and operations in future. TOML recipes configure measurement parameters. A general workflow recipe engine, chip hierarchy, GUI, and RBER/Vref/disturb remain future work.
- The original main had active ISPP despite comments, repeated RuntimeError catch with unreachable CSV rewrite. New default is offline; explicit simulation/hardware, optional programming; mapping is read-only; no automatic exclusion/remapping of leaky WL.
- Mock only implements needed NI-like API and deterministic synthetic curves; pulse mock always shifts threshold upward and does not model timing, electrical response or downward programming. Real NI packages were not installed or tested. Driver package compatibility remains unknown.
