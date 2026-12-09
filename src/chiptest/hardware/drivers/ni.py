"""NI imports are opt-in; the vendor runtime is required only for real tests."""
from importlib import import_module
from types import SimpleNamespace


def load_ni_drivers():
    try:
        return SimpleNamespace(**{name: import_module(name) for name in ("nidcpower", "niswitch", "nifgen")})
    except ImportError as exc:
        raise RuntimeError("Install the lab-validated NI Python packages and NI runtime first.") from exc
