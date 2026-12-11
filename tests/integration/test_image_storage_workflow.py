import csv
import json

import numpy as np
import pytest
from PIL import Image

from chiptest.app.image_storage_cli import main
from chiptest.applications.image_storage import workflow


@pytest.mark.parametrize("failure", [None, "program", "read"])
def test_image_workflow(tmp_path, example_dir, monkeypatch, failure):
    image = Image.new("L", (32, 32), 0)
    image.putpixel((0, 0), 255)
    image.save(tmp_path / "input.png")
    recipe = tmp_path / "image.toml"
    recipe.write_text('[image_storage]\nimage = "input.png"\npulse_count = 2\nread_wait = 0.25\n')
    output = tmp_path / "result"
    events = []
    pulse = workflow.DeviceTester.generate_program_pulse
    read = workflow.read_currents

    def track_pulse(tester, *args):
        events.append(("pulse", tester.device_id))
        assert tester.NUMBER_OF_SAMPLES == 64000
        assert tester.program_pulse_width == 1e-6
        assert tester.base_voltage == 8
        assert (output / "figures/target_image.png").exists()
        return False if failure == "program" else pulse(tester, *args)

    def track_read(tester, vg, vd, wait):
        events.append(("read", tester.device_id))
        assert (vg, vd, wait) == (0.1, 0.3, 0.25)
        if failure == "read" and tester.device_id == 1:
            raise ValueError("injected read failure")
        return read(tester, vg, vd, wait)

    monkeypatch.setattr(workflow.DeviceTester, "generate_program_pulse", track_pulse)
    monkeypatch.setattr(workflow, "read_currents", track_read)
    assert main([
        "--config-dir", str(example_dir), "--recipe", str(recipe), "--output", str(output),
        "--simulate", "--number-of-samples", "64000", "--read-vg", "0.1", "--read-vd", "0.3",
        "--pulse-width", "1e-6", "--program-voltage", "8", "--current-threshold", "8e-8",
        "--log-current",
    ]) == int(failure is not None)
    assert events == [("pulse", 0)] * (1 if failure == "program" else 2) + [("read", 0), ("read", 1)]
    summary = json.loads((output / "metadata.json").read_text())["summary"]
    assert summary["unmapped"] == 1022
    assert summary["read_failed"] == int(failure == "read")
    assert summary["programming_failed"] == int(failure == "program")
    assert summary["rber"] == (0.5 if failure == "program" else 0)
    assert summary["read_coverage"] == (0.5 if failure == "read" else 1)
    target = output / "processed/target_image.csv"
    assert target.read_bytes() == (output / "raw/target_bits.csv").read_bytes()
    target_bits = np.loadtxt(target, delimiter=",")
    assert target_bits.shape == (32, 32)
    assert target_bits[0, 0] == target_bits.sum() == 1
    matrix = np.loadtxt(output / "processed/current_matrix.csv", delimiter=",")
    assert np.isfinite(matrix[0, 0])
    assert np.isnan(matrix[0, 1]) == (failure == "read")
    assert np.isnan(matrix.flat[2:]).all()
    with (output / "raw/programming_log.csv").open() as stream:
        assert [row["status"] for row in csv.DictReader(stream)][1] == "skipped_zero"
