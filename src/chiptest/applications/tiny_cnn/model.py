"""Validated improved-model assets and NumPy inference."""
import csv
import json
from math import isfinite, sqrt

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

SHAPES = {"conv1": (4, 1, 3, 3), "conv2": (4, 4, 3, 3), "fc": (10, 16)}
PREFIX = "hardware_aware_"
DIGITAL = {f"bn{i}.{key}": (4,) for i in (1, 2)
           for key in ("running_mean", "running_var", "weight", "bias")}
DIGITAL["bias"] = (10,)


def csv_rows(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def matrix(path):
    result = np.loadtxt(path, delimiter=",")
    if result.shape != (32, 32):
        raise ValueError(f"{path}: expected a 32×32 matrix")
    return result


def coord(row, r, c):
    pair = int(row[r]) - 1, int(row[c]) - 1
    if not all(0 <= index < 32 for index in pair):
        raise ValueError(f"Logical cell outside array: {pair}")
    return pair


class Model:
    def __init__(self, directory):
        summary = json.loads((directory / "summary.json").read_text())
        self.reference = float(summary["reference_current_A"])
        if not isfinite(self.reference) or self.reference <= 0 or summary["dilation"] != [3, 2]:
            raise ValueError("Invalid reference current or unexpected improved-model dilation")
        self.target = matrix(directory / f"{PREFIX}target_bits_32x32.csv")
        self.weights = {}
        self.cells = {}
        weights = csv_rows(directory / f"{PREFIX}weights.csv")
        cells = csv_rows(directory / f"{PREFIX}cell_mapping.csv")
        cell_index = {(r["layer"], int(r["output_index"]), int(r["flattened_input_index"]), r["side"]): r
                      for r in cells}
        if len(weights) != 340 or len(cells) != 680 or len(cell_index) != 680:
            raise ValueError("Expected 340 weights and 680 unique differential entries")
        for layer, shape in SHAPES.items():
            selected = sorted((r for r in weights if r["layer"] == layer),
                              key=lambda r: (int(r["output_index"]), int(r["flattened_input_index"])))
            fan_in = int(np.prod(shape[1:]))
            expected = list(np.ndindex(shape[0], fan_in))
            if [(int(r["output_index"]), int(r["flattened_input_index"])) for r in selected] != expected:
                raise ValueError(f"{layer}: incomplete or duplicate weight indices")
            self.weights[layer] = []
            for row, (output, index) in zip(selected, expected):
                ideal = int(row["ideal_weight"])
                if ideal not in (-1, 1):
                    raise ValueError(f"{layer}: nonbinary ideal weight")
                pair = []
                for side, name, bit in (("+", "plus", int(ideal == 1)), ("-", "minus", int(ideal == -1))):
                    address = coord(row, f"{name}_row", f"{name}_col")
                    cell = cell_index[layer, output, index, side]
                    if (address in self.cells or address != coord(cell, "row_1based", "col_1based")
                            or int(cell["target_bit"]) != bit or int(cell["ideal_weight"]) != ideal
                            or self.target[address] != bit):
                        raise ValueError(f"Inconsistent or duplicate model cell: {address}")
                    self.cells[address] = dict(layer=layer, output_index=output, input_index=index,
                                               side=side, tile=index//12 if layer == "conv2" else 0,
                                               target="H" if bit else "L")
                    pair.append(address)
                self.weights[layer].append((ideal, *pair))

    def effective(self, currents=None, reference=None):
        reference = self.reference if reference is None else reference
        if not isfinite(reference) or reference <= 0:
            raise ValueError("Reference current must be positive and finite")
        result = {}
        for layer, records in self.weights.items():
            values = []
            for ideal, plus, minus in records:
                if currents is None:
                    values.append(ideal)
                else:
                    if not np.isfinite([currents[plus], currents[minus]]).all():
                        raise ValueError(f"{layer}: missing or invalid differential current at {plus}, {minus}")
                    values.append((currents[plus] - currents[minus]) / reference)
            result[layer] = np.array(values).reshape(SHAPES[layer])
            if not np.isfinite(result[layer]).all():
                raise ValueError(f"{layer}: current normalization produced nonfinite weights")
        return result


def export_digital(directory, destination):
    try:
        import torch
    except ImportError as exc:
        raise ValueError("Export requires PyTorch on the conversion computer only") from exc
    model = Model(directory)
    checkpoint = torch.load(directory / f"{PREFIX}model.pt", map_location="cpu", weights_only=True)
    state = checkpoint["state_dict"]
    for layer, ideal in model.effective().items():
        trained = state[f"params.{layer}"].detach().cpu().numpy()
        if trained.shape != ideal.shape or not np.isfinite(trained).all() or not np.array_equal(
            np.where(trained >= 0, 1, -1), ideal
        ):
            raise ValueError(f"Checkpoint and ideal-weight export differ in {layer}")
    arrays = {key: state[key].detach().cpu().numpy() for key in DIGITAL}
    with destination.open("xb") as stream:
        np.savez(stream, **arrays, reference_current_A=model.reference,
                 dilation=[3, 2], padding=[3, 2], input_shape=[1, 32, 32],
                 conv1_shape=SHAPES["conv1"], conv2_shape=SHAPES["conv2"], fc_shape=SHAPES["fc"],
                 max_pool=[2, 2], average_pool=[2, 2], bn_epsilon=1e-5)


def load_digital(path):
    with np.load(path, allow_pickle=False) as archive:
        data = {name: archive[name].astype(np.float32) for name in DIGITAL}
    for name, array in data.items():
        if array.shape != DIGITAL[name] or not np.isfinite(array).all():
            raise ValueError(f"Invalid digital parameter: {name}")
    for layer in ("bn1", "bn2"):
        if (data[f"{layer}.running_var"] < 0).any():
            raise ValueError(f"Invalid batch normalization variance: {layer}")
    return data


def conv_relu(x, weight, digital, name, dilation):
    padded = np.pad(x, ((0, 0), (0, 0), (dilation, dilation), (dilation, dilation)))
    span = 1 + 2 * dilation
    windows = sliding_window_view(padded, (span, span), axis=(-2, -1))[..., ::dilation, ::dilation]
    features = np.einsum("bchwij,ocij->bohw", windows, weight, optimize=True)
    mean, variance, scale, bias = (digital[f"{name}.{k}"][None, :, None, None]
                                  for k in ("running_mean", "running_var", "weight", "bias"))
    return np.maximum((features - mean) / np.sqrt(variance + np.float32(1e-5)) * scale + bias, 0)


def forward(images, weights, digital):
    images = np.asarray(images, dtype=np.float32)
    if images.ndim != 4 or images.shape[1:] != (1, 32, 32) or not np.isfinite(images).all():
        raise ValueError("Expected finite inputs of shape N×1×32×32")
    w = {layer: (value / sqrt(np.prod(value.shape[1:]))).astype(np.float32)
         for layer, value in weights.items()}
    first = conv_relu(images, w["conv1"], digital, "bn1", 3)
    pooled = first.reshape(-1, 4, 16, 2, 16, 2).max(axis=(3, 5))
    second = conv_relu(pooled, w["conv2"], digital, "bn2", 2)
    features = second.reshape(-1, 4, 2, 8, 2, 8).mean(axis=(3, 5)).reshape(-1, 16)
    return features @ w["fc"].T + digital["bias"], first, second
