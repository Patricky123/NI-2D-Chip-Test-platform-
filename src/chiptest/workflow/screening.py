"""Screen using the final point of the forward sweep."""

def passes_screening(data, minimum_current=100e-9):
    if data is None or data.get("sweep_type") not in {"dual", "single"}:
        raise ValueError("Screening requires a completed IDVG sweep")
    forward_points = data.get("forward_points", len(data["id"]))
    return abs(data["id"][forward_points - 1]) >= minimum_current
