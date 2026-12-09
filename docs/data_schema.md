# Data schema (V0.1)

Each run requires a new output folder. `metadata.json` records mode/simulated, run ID, timestamp (UTC), Git revision when available, device IDs, inputs' SHA-256, screening/test parameters and targets. `config_snapshot/` contains the three exact input files. `run_summary.csv` contains device_id,status,detail,mode. If a run stops early, the summary only includes attempted devices. `pass` means the requested flow completed under current software criteria, not certified chip yield. `skipped` is a screening skip, `fail` is target not reached, `error` is execution error.

Legacy outputs per device:
- `device_<id>_ispp/pre_ispp_test/idvg_dual_cycle_0_pre_ispp.csv` + PNG, initial_threshold_voltage.txt when extraction succeeds.
- `target_<Vt to 1 decimal>V/idvg_cycle_<cycle>.csv` or dual variant, corresponding PNG, ISPP results CSV, evolution PNG when pulse data exists.
- `multi_target_summary/multi_target_summary.csv`, final_idvg_comparison.png, threshold_evolution_comparison.png.

IDVG CSV fields: Vg(V), Id(A), Ig(A), Vd(V), Ig_off1, Ig_off2, Sweep_Direction. Single sweep leaves off currents blank. Dual sweep records them. Legacy rounding and nominal voltage labels retained; actual device terminal voltages need hardware review.
ISPP CSV: cycle, gate_voltage(V), drain_voltage(V), voltage_sum(V), threshold_voltage(V), target_vt(V). Nominal pulse values are not measured waveform amplitudes. Summary retains legacy column names/semantics (including total_cycles which counts recorded points including cycle 0).

Raw/processed and figures are not yet separate on disk within the compatibility folder; planned V0.2 schema adds chip_id, array_id, address, per-sample timestamp, units, schema version, expected/read bits, status and run metadata. Preserve legacy CSV compatibility. Keep real data private and never label simulated output as measured.
