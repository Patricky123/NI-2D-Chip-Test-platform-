"""Reconstruct and score only valid device readings."""
import numpy as np


def analyze(bits, mapping, programming, reads, threshold, decision):
    current = np.full(bits.shape, np.nan)
    for row in reads:
        if row["status"] == "pass":
            current[row["row"], row["col"]] = row["drain_current"]
    valid = np.isfinite(current)
    classified = abs(current) < threshold if decision == "below" else abs(current) >= threshold
    readout = np.where(valid, classified, np.nan)
    errors = np.where(valid, classified != bits, np.nan)
    mapped = sum(row["device_id"] is not None for row in mapping)
    valid_count = int(valid.sum())
    error_count = int(np.nansum(errors))
    return current, readout, errors, dict(
        mapped=mapped, unmapped=bits.size - mapped, valid_reads=valid_count,
        programming_failed=sum(row["status"] == "failed" for row in programming),
        programming_unattempted=sum(row["status"] == "unattempted" for row in programming),
        read_failed=sum(row["status"] == "failed" for row in reads),
        read_unattempted=mapped - len(reads),
        error_bits=error_count, rber=error_count / valid_count if valid_count else None,
        read_coverage=valid_count / mapped if mapped else None,
    )
