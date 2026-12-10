"""Write pixel-exact binary maps and a labeled current map."""
import numpy as np
from PIL import Image


def binary_map(path, bits):
    rgb = np.full((*bits.shape, 3), 128, dtype=np.uint8)
    rgb[bits == 0] = (0, 0, 255)
    rgb[bits == 1] = (255, 0, 0)
    Image.fromarray(rgb).save(path)


def current_map(path, currents, logarithmic):
    from matplotlib import colormaps
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.colors import SymLogNorm
    from matplotlib.figure import Figure

    figure = Figure()
    FigureCanvasAgg(figure)
    axes = figure.subplots()
    cmap = colormaps["viridis"].with_extremes(bad="gray")
    finite = np.abs(currents[np.isfinite(currents) & (currents != 0)])
    norm = SymLogNorm(float(finite.min()) if finite.size else 1e-12) if logarithmic else None
    image = axes.imshow(currents, cmap=cmap, norm=norm, interpolation="nearest")
    axes.set(title="Read Current Map", xlabel="Column", ylabel="Row")
    figure.colorbar(image, label="Drain current (A)")
    figure.savefig(path)
