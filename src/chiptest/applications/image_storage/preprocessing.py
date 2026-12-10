"""Prepare 32×32 image data."""
import numpy as np
from PIL import Image

SIZE = 32


def prepare_image(path, threshold, invert):
    with Image.open(path) as source:
        original = source.convert("RGBA")
        gray = source.convert("L").resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    bits = np.asarray(gray) >= threshold
    return original, (bits ^ invert).astype(int)
