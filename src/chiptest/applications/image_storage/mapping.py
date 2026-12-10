"""Map pixels to CSV rows without sorting the device table."""
import csv
from itertools import islice

FIELDS = ("device_id", "WL", "BL", "SL")


def map_pixels(bits, device_csv):
    with device_csv.open(newline="", encoding="utf-8-sig") as stream:
        devices = list(islice(csv.DictReader(stream), bits.size))
    mapping = []
    for index, bit in enumerate(bits.flat):
        row, col = divmod(index, bits.shape[1])
        device = devices[index] if index < len(devices) else None
        fields = {key: int(device[key]) if device is not None else None for key in FIELDS}
        mapping.append(dict(row=row, col=col, target=int(bit), **fields))
    return mapping
