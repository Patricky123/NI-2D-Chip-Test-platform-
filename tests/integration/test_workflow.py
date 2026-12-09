import csv
import json
from pathlib import Path
import pytest
from chiptest.workflow.runner import plan, run_batch
from chiptest.device import DeviceTester
from chiptest.hardware.drivers.mock import load_mock_drivers


def test_idvg_only(example_dir, tmp_path):
    out = tmp_path / 'dc'
    rows = run_batch(example_dir, out, mode='simulate', device_ids=[0])
    assert rows[0]['status'] == 'pass'
    assert json.loads((out / 'metadata.json').read_text())['simulated'] is True
    f = out / 'device_0_ispp/pre_ispp_test/idvg_dual_cycle_0_pre_ispp.csv'
    with f.open() as fh:
        data = list(csv.DictReader(fh))
    assert len(data) == 102
    assert data[50]['Sweep_Direction'] == 'Forward'
    assert data[51]['Sweep_Direction'] == 'Backward'
    assert f.with_suffix('.png').stat().st_size > 0
    assert (out / 'config_snapshot/device_info.csv').read_bytes() == (example_dir / 'device_info.csv').read_bytes()
    with pytest.raises(FileExistsError):
        run_batch(example_dir, out, mode='simulate', device_ids=[0])


def test_program_verify_and_report(example_dir, tmp_path):
    out = tmp_path / 'ispp'
    rows = run_batch(example_dir, out, mode='simulate', programming=True, device_ids=[0], targets=[1.0, 1.5])
    assert rows[0]['status'] == 'pass'
    root = out / 'device_0_ispp'
    for target in ('1.0', '1.5'):
        f = root / f'target_{target}V' / f'ispp_results_target_{target}V.csv'
        with f.open() as fh:
            results = list(csv.DictReader(fh))
        assert float(results[-1]['threshold_voltage(V)']) == pytest.approx(float(target), abs=.05)
    assert (root / 'multi_target_summary/final_idvg_comparison.png').stat().st_size > 0
    assert (root / 'multi_target_summary/threshold_evolution_comparison.png').stat().st_size > 0


def test_leakage_closes_all(example_dir, tmp_path):
    cfg = plan(example_dir)[0]
    drivers = load_mock_drivers(cfg)
    drivers.state.leakage = True
    tester = DeviceTester(cfg, str(tmp_path), drivers=drivers, wait=lambda _: None)
    assert tester.connect_all_instruments(programming=False)
    assert not tester.pre_ispp_dualsweep_test()
    assert tester.safety_fault
    assert not tester.switch_sessions and not tester.dcpower_sessions
    assert not any(event[0] == 'open' and event[1] == 'awg' for event in drivers.state.events)


def test_synthetic_wiring_rejected_for_real(example_dir, tmp_path):
    with pytest.raises(ValueError, match='Synthetic'):
        run_batch(example_dir, tmp_path / 'real', mode='hardware', device_ids=[0])


def test_cleanup_failure_is_reported(example_dir, tmp_path):
    cfg = plan(example_dir)[0]
    drivers = load_mock_drivers(cfg)
    tester = DeviceTester(cfg, str(tmp_path), drivers=drivers, wait=lambda _: None)
    assert tester.connect_all_instruments(programming=False)
    session = next(iter(tester.dcpower_sessions.values()))
    def broken():
        raise RuntimeError('injected cleanup error')
    session.abort = broken
    with pytest.raises(RuntimeError, match='cleanup failed'):
        tester.close_all_instruments()
    assert tester.cleanup_errors
    assert not tester.switch_sessions and not tester.dcpower_sessions
