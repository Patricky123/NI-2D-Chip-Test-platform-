"""Image experiment parameters use the existing recipe reader and TOML writer."""
from dataclasses import asdict, dataclass

from chiptest.parameters.defaults import ISPP_DEFAULTS
from chiptest.parameters.validator import is_number, POSITIVE_PULSE_MIN, POSITIVE_PULSE_MAX


@dataclass(frozen=True)
class ImageParameters:
    image: str = ""
    threshold: int = 128
    invert: bool = False
    program_voltage: float = ISPP_DEFAULTS.base_voltage
    polarity: str = "positive"
    pulse_width: float = ISPP_DEFAULTS.pulse_width
    pulse_count: int = 1
    number_of_samples: int = ISPP_DEFAULTS.number_of_samples
    read_vg: float = 0.0
    read_vd: float = 0.5
    read_wait: float = 0.1
    current_threshold: float = 8.5e-8
    decision: str = "below"


def resolve(recipe, overrides):
    if recipe.keys() - {"image_storage"} or not isinstance(recipe.get("image_storage", {}), dict):
        raise ValueError("Expected only an [image_storage] recipe table")
    values = asdict(ImageParameters())
    for settings in (recipe.get("image_storage", {}), overrides):
        for key, value in settings.items():
            if key not in values:
                raise ValueError(f"Unknown image parameter: {key}")
            expected = type(values[key])
            if not (is_number(value) if expected is float else type(value) is expected):
                raise ValueError(f"Invalid value for {key}: {value!r}")
        values.update(settings)
    p = ImageParameters(**values)
    if not p.image or not 0 <= p.threshold <= 255:
        raise ValueError("An image path and a threshold in [0, 255] are required")
    if not POSITIVE_PULSE_MIN <= p.program_voltage <= POSITIVE_PULSE_MAX:
        raise ValueError("Program voltage magnitude must be within the existing 0.5–12 V clamp")
    if p.polarity not in {"positive", "negative"} or p.decision not in {"below", "above"}:
        raise ValueError("Use positive/negative polarity and below/above decision")
    if min(p.pulse_width, p.pulse_count, p.number_of_samples) <= 0:
        raise ValueError("Pulse width, pulse count and sample count must be positive")
    if min(p.read_wait, p.current_threshold) < 0:
        raise ValueError("Read wait and current threshold must be nonnegative")
    return p
