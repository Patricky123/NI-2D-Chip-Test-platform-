"""Legacy screening uses the final forward sweep point at 4 V."""

def passes_screening(data, minimum_current=100e-9):
    if data is None or data.get("sweep_type") != "dual":
        raise ValueError("Screening requires a completed dual sweep")
    return abs(data["id"][data["forward_points"] - 1]) >= minimum_current
