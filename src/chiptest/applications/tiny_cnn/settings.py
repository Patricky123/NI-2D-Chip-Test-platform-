"""Recipe settings with explicit H/L pulse assignments."""
from dataclasses import asdict, dataclass
from types import SimpleNamespace

from chiptest.parameters.defaults import ISPP_DEFAULTS
from chiptest.parameters.validator import is_number, POSITIVE_PULSE_MIN, POSITIVE_PULSE_MAX


@dataclass(frozen=True)
class Settings:
    read_vg: float = 0.0
    read_vd: float = 0.5
    settling_time: float = 0.1
    read_repeats: int = 1
    high_polarity: str = ""
    low_polarity: str = ""
    initial_state: str = ""
    state_threshold: float = 0.0
    high_voltage: float = ISPP_DEFAULTS.base_voltage
    low_voltage: float = ISPP_DEFAULTS.reduction_voltage
    pulse_width: float = ISPP_DEFAULTS.pulse_width
    pulse_count: int = 1
    number_of_samples: int = ISPP_DEFAULTS.number_of_samples

    def pulse_settings(self, polarity):
        return SimpleNamespace(program_voltage=self.high_voltage if polarity == self.high_polarity else self.low_voltage,
                               polarity=polarity, pulse_width=self.pulse_width, pulse_count=self.pulse_count,
                               number_of_samples=self.number_of_samples, read_vg=self.read_vg,
                               read_vd=self.read_vd, read_wait=self.settling_time)


def resolve(recipe, overrides):
    if recipe.keys() - {"tiny_cnn"} or not isinstance(recipe.get("tiny_cnn", {}), dict):
        raise ValueError("Expected only a [tiny_cnn] recipe table")
    defaults = asdict(Settings())
    for data in (recipe.get("tiny_cnn", {}), overrides):
        for key, value in data.items():
            if key not in defaults:
                raise ValueError(f"Unknown CNN setting: {key}")
            expected = type(defaults[key])
            if not (is_number(value) if expected is float else type(value) is expected):
                raise ValueError(f"Invalid value for {key}: {value!r}")
    params = Settings(**(defaults | recipe.get("tiny_cnn", {}) | overrides))
    if min(params.pulse_count, params.read_repeats, params.number_of_samples, params.pulse_width) <= 0:
        raise ValueError("Pulse width and counts must be positive")
    if min(params.settling_time, params.state_threshold) < 0:
        raise ValueError("Settling time and state threshold must be nonnegative")
    for voltage in (params.high_voltage, params.low_voltage):
        if not POSITIVE_PULSE_MIN <= voltage <= POSITIVE_PULSE_MAX:
            raise ValueError("Program voltage magnitude is outside the 0.5–12 V clamp")
    return params
