import csv
import json

import pytest

from chiptest.app.cli import main
from chiptest.parameters.loader import load_recipe


def read_rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def test_dry_run_has_no_instrument_sessions_or_output(example_dir, tmp_path, monkeypatch, capsys):
    from chiptest.device import DeviceTester
    from chiptest.hardware.drivers import mock, ni

    def unexpected(*args, **kwargs):
        pytest.fail("Offline preview attempted to load a driver or connect")

    monkeypatch.setattr(mock, "load_mock_drivers", unexpected)
    monkeypatch.setattr(ni, "load_ni_drivers", unexpected)
    monkeypatch.setattr(DeviceTester, "connect_all_instruments", unexpected)
    output = tmp_path / "preview"
    assert main([
        "--config-dir", str(example_dir), "--dry-run", "--simulate", "--output", str(output),
        "--programming", "--points", "9", "--target", "1.5",
    ]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["parameters"]["idvg"]["points"] == 9
    assert data["parameters"]["ispp"]["target"] == [1.5]
    assert len(data["routes"]) == 2
    assert all("waveform" in route["instrument_config"] for route in data["routes"])
    assert not output.exists()


def test_cli_changes_idvg_screening_and_threshold(example_dir, tmp_path):
    recipe = tmp_path / "recipe.toml"
    recipe.write_text('[idvg]\npoints = 17\nvd = 0.25\n')
    output = tmp_path / "measure"
    assert main([
        "--config-dir", str(example_dir), "--simulate", "--device", "0",
        "--output", str(output), "--recipe", str(recipe), "--points", "9",
        "--vg-start", "-3", "--vg-stop", "3", "--sweep-mode", "single",
        "--settling-time", "0", "--target-current", "2e-7", "--screening-current", "1",
    ]) == 0
    folder = output / "device_0_ispp/pre_ispp_test"
    samples = read_rows(folder / "idvg_cycle_0_pre_ispp.csv")
    assert len(samples) == 9
    assert [float(samples[i]["Vg(V)"]) for i in (0, -1)] == [-3, 3]
    assert {sample["Vd(V)"] for sample in samples} == {"0.25"}
    assert {sample["Sweep_Direction"] for sample in samples} == {"Single"}
    assert "2.00e-07A" in (folder / "initial_threshold_voltage.txt").read_text()
    assert read_rows(output / "run_summary.csv")[0]["status"] == "skipped"
    record = load_recipe(output / "resolved_parameters.toml")
    assert record == json.loads((output / "metadata.json").read_text())["resolved_parameters"]
    assert record["idvg"] == dict(vg_start=-3, vg_stop=3, vd=0.25, points=9, sweep_mode="single",
                                 settling_time=0, target_current=2e-7, screening_current=1)


def test_cli_changes_programming_and_verify(example_dir, tmp_path, monkeypatch):
    from chiptest import device

    waits = []
    original_tester = device.DeviceTester

    def record_waits(*args, **kwargs):
        kwargs["wait"] = waits.append
        tester = original_tester(*args, **kwargs)
        assert tester.POSITIVE_WAVE == [1] * 64 + [0] * 63936
        assert tester.NEGATIVE_WAVE == [-1] * 64 + [0] * 63936
        return tester

    monkeypatch.setattr(device, "DeviceTester", record_waits)
    recipe = tmp_path / "recipe.toml"
    recipe.write_text("[ispp]\ntarget = [1.0]\nmax_cycles = 2\n")
    output = tmp_path / "program"
    assert main([
        "--config-dir", str(example_dir), "--simulate", "--device", "0",
        "--output", str(output), "--recipe", str(recipe), "--target", "1.5", "--settling-time", "0.012",
        "--number-of-samples", "64000", "--base-voltage", "8", "--voltage-step", "0.3", "--reduction-voltage", "5",
        "--vt-tolerance", "0.1", "--pulse-width", "0.000001",
        "--verify-vg-start", "-2.1", "--verify-vg-stop", "2.1", "--verify-points", "85",
    ]) == 0
    folder = output / "device_0_ispp/target_1.5V"
    pulses = read_rows(folder / "ispp_results_target_1.5V.csv")
    assert len(pulses) == 2
    assert waits.count(1e-6) == 2
    assert waits.count(0.012) == 102
    assert float(pulses[0]["gate_voltage(V)"]) == pytest.approx(8.3)
    assert float(pulses[0]["drain_voltage(V)"]) == pytest.approx(-8.3)
    verify = read_rows(folder / "idvg_cycle_1.csv")
    assert len(verify) == 85
    assert [float(verify[i]["Vg(V)"]) for i in (0, -1)] == [-2.1, 2.1]
    record = load_recipe(output / "resolved_parameters.toml")
    assert record == json.loads((output / "metadata.json").read_text())["resolved_parameters"]
    assert record["ispp"] == dict(
        target=[1.5], base_voltage=8, reduction_voltage=5, voltage_step=0.3, vt_tolerance=0.1,
        pulse_width=1e-6, max_cycles=2, verify_vg_start=-2.1, verify_vg_stop=2.1, verify_points=85, number_of_samples=64000,
        verify_vd=0.5, verify_sweep_mode="single", verify_settling_time=0.01,
    )


@pytest.mark.parametrize("args", [["--points", "1"], ["--unknown-parameter", "1"], ["--max-cycles", "2"]])
def test_cli_rejects_invalid_settings(example_dir, args):
    with pytest.raises(SystemExit) as failure:
        main(["--config-dir", str(example_dir), "--dry-run", *args])
    assert failure.value.code == 2
