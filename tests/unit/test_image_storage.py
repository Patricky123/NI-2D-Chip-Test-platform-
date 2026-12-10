import csv

import numpy as np
import pytest
from PIL import Image

from chiptest.applications.image_storage.mapping import map_pixels
from chiptest.applications.image_storage.preprocessing import prepare_image
from chiptest.applications.image_storage.visualization import binary_map


@pytest.mark.parametrize("count", [3, 1024, 1030])
def test_csv_order_and_truncation(tmp_path, count):
    path = tmp_path / "devices.csv"
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["device_id", "WL", "BL", "SL"])
        writer.writerows((count - i, i, 2, 3) for i in range(count))
    pixels = map_pixels(np.zeros((32, 32)), path)
    assert len(pixels) == 1024
    assert [row["device_id"] for row in pixels[:min(count, 1024)]] == list(
        range(count, count - min(count, 1024), -1)
    )
    assert (pixels[32]["row"], pixels[32]["col"]) == (1, 0)
    assert all(row["device_id"] is None for row in pixels[count:])


def test_resize_invert_and_colors(tmp_path):
    source = tmp_path / "source.bmp"
    Image.new("RGB", (64, 50), "white").save(source)
    original, bits = prepare_image(source, 128, True)
    assert original.size == (64, 50)
    assert bits.shape == (32, 32)
    assert not bits.any()
    preview = tmp_path / "preview.png"
    binary_map(preview, np.array([[1, 0, np.nan]]))
    with Image.open(preview) as image:
        assert list(map(tuple, np.asarray(image)[0])) == [(255, 0, 0), (0, 0, 255), (128, 128, 128)]
