import csv
import json
import os
import shutil
from pathlib import Path

import numpy as np
import pytest

from chiptest.app.tiny_cnn_cli import main
from chiptest.applications.tiny_cnn.hardware import route_plan
from chiptest.applications.tiny_cnn.model import Model, export_digital, forward, load_digital, matrix


@pytest.fixture(scope="module")
def assets():
    path = os.getenv("CHIPTEST_CNN_IMPROVED")
    if not path:
        pytest.skip("Set CHIPTEST_CNN_IMPROVED to attachment's improved directory")
    return Path(path)


@pytest.fixture
def config(example_dir, tmp_path):
    directory = tmp_path / "fixture"
    shutil.copytree(example_dir, directory)
    device_path = directory / "device_info.csv"
    with device_path.open(newline="") as stream:
        template = next(csv.DictReader(stream))
    with device_path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(template))
        writer.writeheader()
        writer.writerows(dict(template, device_id=2000-i, WL=i//32, BL=i%32,
                              all_WL=str(list(range(32)))) for i in range(1024))
    with (directory / "port_switch_map.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("port_type", "port_number", "switch_resource", "output_channel"))
        writer.writerow(("SL", 0, "SIM_MX", "c0"))
        writer.writerows((role, i, "SIM_MX", f"c{offset+i}") for role, offset in
                         (("BL", 1), ("WL", 33)) for i in range(32))
    return directory


def test_original_predictions_and_numpy_export(assets, tmp_path):
    pytest.importorskip("torch")
    model = Model(assets)
    path = tmp_path / "digital.npz"
    export_digital(assets, path)
    currents = matrix(assets / "hardware_aware_current_A_32x32.csv")
    with np.load(assets / "test_examples.npz") as dataset:
        logits = forward(dataset["images"], model.effective(currents), load_digital(path))[0]
        np.testing.assert_array_equal(logits.argmax(axis=1), dataset["predictions"])
    address = next(iter(model.cells))
    currents[address] = np.nan
    with pytest.raises(ValueError, match="missing or invalid differential"):
        model.effective(currents)


def test_program_then_read_with_persistent_mock(assets, config, tmp_path):
    common = ["--model-dir", str(assets), "--config-dir", str(config), "--row-order"]
    model = Model(assets)
    rows, _ = route_plan(model, config, None, True, True, programming=True)
    assert len(rows) == 1024
    assert rows[0]["device_id"] == 2000
    program = tmp_path / "program"
    read = tmp_path / "read"
    assert main(["program", *common, "--simulate", "--output", str(program),
                 "--initial-state", "L", "--state-threshold", "1e-7",
                 "--high-polarity", "negative", "--low-polarity", "positive",
                 "--number-of-samples", "640"]) == 0
    with (program / "device_log.csv").open() as stream:
        log = list(csv.DictReader(stream))
    assert len(log) == 1360
    assert all(row["phase"] == "initial_check" for row in log[:680])
    programmed = [row for row in log[680:] if row["status"] == "pass"]
    assert len(programmed) == 340
    assert all(row["target"] == "H" and row["polarity"] == "negative" and row["number_of_samples"] == "640"
               for row in programmed)
    assert main(["read", *common, "--simulate", "--output", str(read), "--read-repeats", "2",
                 "--number-of-samples", "640", "--simulated-state", str(program / "simulated_state.json")]) == 0
    currents = matrix(read / "current_matrix.csv")
    assert np.isfinite(currents).sum() == 680
    assert json.loads((read / "metadata.json").read_text())["mode"] == "simulate"
    for name, effective in model.effective(currents).items():
        np.testing.assert_array_equal(np.sign(effective), model.effective()[name])


def test_missing_and_duplicate_address_rejected(assets, config, tmp_path):
    model = Model(assets)
    path = tmp_path / "bad.csv"
    path.write_text("row_1based,col_1based,device_id\n1,1,2000\n")
    with pytest.raises(ValueError, match="Missing"):
        route_plan(model, config, path, False, False, programming=True)
    with path.open("a") as stream:
        stream.write("1,2,2000\n")
    with pytest.raises(ValueError, match="Duplicate physical"):
        route_plan(model, config, path, False, False, programming=True)
