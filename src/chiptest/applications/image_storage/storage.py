"""CSV and run-directory helpers."""
import csv

import numpy as np


def write_csv(path, fields, rows, *, append=False):
    header = not append or not path.exists()
    with path.open("a" if append else "w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        if header:
            writer.writeheader()
        writer.writerows(rows)


def write_matrix(path, matrix):
    np.savetxt(path, matrix, fmt="%.17g", delimiter=",")
