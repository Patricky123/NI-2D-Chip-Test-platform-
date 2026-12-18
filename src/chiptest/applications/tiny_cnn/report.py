"""Offline inference artifacts and figures."""
import hashlib
import json

import numpy as np
from PIL import Image

from chiptest.applications.image_storage.storage import write_csv, write_matrix

from .model import PREFIX, forward, load_digital, matrix


def current_source(args, metadata):
    if args.source == "ideal":
        if args.currents:
            raise ValueError("Ideal inference takes no current matrix")
        return None
    path = args.currents
    if args.source == "simulated" and path is None:
        path = args.model_dir / f"{PREFIX}current_A_32x32.csv"
    if path is None:
        raise ValueError("Measured inference requires --currents from a hardware read")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if args.source == "measured":
        record = json.loads((path.parent / "metadata.json").read_text())
        if (record.get("command") != "read" or record.get("mode") != "hardware"
                or record.get("current_sha256") != digest):
            raise ValueError("Measured inference requires a provenance-matched hardware read matrix")
    metadata.update(current_path=str(path.resolve()), current_sha256=digest)
    return matrix(path)


def figure(path, arrays, titles, *, cmap="viridis", regions=False):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.patches import Rectangle

    fig = Figure(figsize=(3.6*len(arrays), 3.5), layout="constrained")
    FigureCanvasAgg(fig)
    axes = fig.subplots(1, len(arrays), squeeze=False)[0]
    for ax, array, name in zip(axes, arrays, titles):
        view = ax.imshow(array, cmap=cmap, aspect="auto")
        view.cmap = view.cmap.with_extremes(bad="gray")
        ax.set_title(name)
        if regions:
            for label, row, col, width, height in (
                ("FC", 0, 0, 20, 16), ("Conv1", 0, 20, 8, 9),
                ("Conv2 / 0", 16, 0, 8, 12), ("Conv2 / 1", 16, 8, 8, 12),
                ("Conv2 / 2", 16, 16, 8, 12),
            ):
                ax.add_patch(Rectangle((col-.5, row-.5), width, height, fill=False, edgecolor="white"))
                ax.text(col, row, label, color="white", fontsize=7)
        fig.colorbar(view, ax=ax, shrink=.7)
    fig.savefig(path)


def infer(command, model, args, output, metadata):
    if args.digital is None:
        raise ValueError("Supply --digital from the export command")
    digital = load_digital(args.digital)
    metadata["digital_sha256"] = hashlib.sha256(args.digital.read_bytes()).hexdigest()
    currents = current_source(args, metadata)
    if (args.reference_current is None) != (args.reference_record is None):
        raise ValueError("Supply both --reference-current and its independent --reference-record")
    ref = model.reference if args.reference_current is None else args.reference_current
    metadata.update(source=args.source, reference_current_A=ref,
                    reference_record=str(args.reference_record.resolve()) if args.reference_record else "model summary",
                    reference_record_sha256=(hashlib.sha256(args.reference_record.read_bytes()).hexdigest()
                                             if args.reference_record else None))
    weights = model.effective(currents, ref)
    ideal = model.effective()
    key = "images"
    if command == "evaluate":
        with np.load(args.dataset or args.model_dir / "test_examples.npz", allow_pickle=False) as dataset:
            images, labels = dataset[key], dataset["labels"]
        if labels.shape != (len(images),) or labels.dtype.kind not in "iu" or not np.isin(labels, range(10)).all():
            raise ValueError("Dataset must have integer labels from 0 to 9")
    else:
        if args.image is None:
            raise ValueError("Supply --image")
        with Image.open(args.image) as original:
            image = original.convert("L").resize((32, 32), Image.Resampling.BILINEAR)
            images = (np.asarray(image, dtype=np.float32) / 255)[None, None]
        labels = None
    if not len(images):
        raise ValueError("No inference images")
    logits, first, second = forward(images[:1], weights, digital)
    if len(images) > 1:
        logits = np.concatenate([logits, *(forward(images[i:i+32], weights, digital)[0]
                                           for i in range(1, len(images), 32))])
    shifted = np.exp(logits - logits.max(axis=1, keepdims=True))
    probabilities = shifted / shifted.sum(axis=1, keepdims=True)
    predictions = logits.argmax(axis=1)
    fields = ["index", "prediction", "label", *(f"p{i}" for i in range(10))]
    write_csv(output / "predictions.csv", fields, (
        dict(index=i, prediction=int(prediction), label=None if labels is None else int(labels[i]),
             **{f"p{k}": float(prob) for k, prob in enumerate(probabilities[i])})
        for i, prediction in enumerate(predictions)
    ))
    if labels is not None:
        confusion = np.zeros((10, 10), dtype=int)
        np.add.at(confusion, (labels, predictions), 1)
        write_matrix(output / "confusion_matrix.csv", confusion)
        figure(output / "confusion_matrix.png", [confusion], ["Rows: true, columns: predicted"])
        metadata["accuracy"] = float((predictions == labels).mean())
    for name, weight in weights.items():
        flat = weight.reshape(weight.shape[0], -1)
        deviation = (weight - ideal[name]).reshape(flat.shape)
        write_matrix(output / f"{name}_effective_weights.csv", flat)
        write_matrix(output / f"{name}_weight_deviation.csv", deviation)
        figure(output / f"{name}_weights.png", [ideal[name].reshape(flat.shape), flat, deviation],
               ["Ideal", "Effective", "Effective − ideal"], cmap="coolwarm")
    if currents is not None:
        write_matrix(output / "current_matrix.csv", currents)
        figure(output / "array_current.png", [currents], ["Drain current (A)"], regions=True)
    write_matrix(output / "target_states.csv", model.target)
    coords = [dict(row_1based=r+1, col_1based=c+1, **cell) for (r, c), cell in sorted(model.cells.items())]
    write_csv(output / "logical_mapping.csv", list(coords[0]), coords)
    figure(output / "input.png", [images[0, 0]], ["First input"], cmap="gray")
    figure(output / "conv1_features.png", first[0], [f"Conv1 {i}" for i in range(4)])
    figure(output / "conv2_features.png", second[0], [f"Conv2 {i}" for i in range(4)])
    metadata["prediction_count"] = len(predictions)
    metadata["first_prediction"] = int(predictions[0])
    return True
