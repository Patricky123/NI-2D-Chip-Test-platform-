import hashlib
import json
from types import SimpleNamespace

import numpy as np
import pytest

from chiptest.applications.tiny_cnn.model import SHAPES, forward
from chiptest.applications.tiny_cnn.report import current_source
from chiptest.applications.tiny_cnn.settings import resolve


def test_numpy_batches_and_bias():
    weights = {key: np.zeros(shape) for key, shape in SHAPES.items()}
    digital = {"bias": np.arange(10)}
    for bn in ("bn1", "bn2"):
        for key in ("running_mean", "running_var", "weight", "bias"):
            digital[f"{bn}.{key}"] = np.ones(4, dtype=np.float32)
    logits, first, second = forward(np.zeros((2, 1, 32, 32)), weights, digital)
    np.testing.assert_array_equal(logits, np.tile(np.arange(10), (2, 1)))
    assert first.shape == (2, 4, 32, 32)
    assert second.shape == (2, 4, 16, 16)


def test_measured_source_rejects_simulation_and_hash_mismatch(tmp_path):
    currents = tmp_path / "current_matrix.csv"
    np.savetxt(currents, np.zeros((32, 32)), delimiter=",")
    meta = tmp_path / "metadata.json"
    digest = hashlib.sha256(currents.read_bytes()).hexdigest()
    args = SimpleNamespace(source="measured", currents=currents)
    for mode, sha in (("simulate", digest), ("hardware", "wrong")):
        meta.write_text(json.dumps(dict(command="read", mode=mode, current_sha256=sha)))
        with pytest.raises(ValueError, match="provenance"):
            current_source(args, {})
    meta.write_text(json.dumps(dict(command="read", mode="hardware", current_sha256=digest)))
    assert current_source(args, {}).shape == (32, 32)


def test_recipe_override_and_validation():
    assert resolve({"tiny_cnn": {"read_repeats": 3}}, {"read_repeats": 2}).read_repeats == 2
    with pytest.raises(ValueError, match="positive"):
        resolve({}, {"number_of_samples": 0})
