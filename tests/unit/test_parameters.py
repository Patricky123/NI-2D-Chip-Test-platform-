from dataclasses import asdict

import pytest

from chiptest.parameters.defaults import IDVG_DEFAULTS, ISPP_DEFAULTS
from chiptest.parameters.loader import load_recipe
from chiptest.parameters.resolver import resolve_parameters
from chiptest.parameters.validator import validate_hardware


def test_defaults_and_precedence(tmp_path):
    recipe = tmp_path / "recipe.toml"
    recipe.write_text('[idvg]\npoints = 12\nvd = 0.3\nsweep_mode = "single"\n[ispp]\ntarget = [1.0, 1.5]\n')
    assert resolve_parameters(programming=True).ispp == ISPP_DEFAULTS
    resolved = resolve_parameters(load_recipe(recipe), idvg_overrides={"points": 9, "settling_time": 0})
    assert asdict(resolved.idvg) == {
        **asdict(IDVG_DEFAULTS), "points": 9, "vd": 0.3, "sweep_mode": "single", "settling_time": 0,
    }
    assert resolved.ispp.target == (1.0, 1.5)
    assert resolve_parameters(load_recipe(recipe)).idvg.settling_time == 0.01


@pytest.mark.parametrize("recipe,match", [
    ({"hardware": {}}, "Unknown recipe"),
    ({"idvg": []}, "must be a table"),
    ({"idvg": {"point": 8}}, "Unknown parameter"),
    ({"idvg": {"points": True}}, "integer"),
    ({"idvg": {"points": 1}}, "integer"),
    ({"idvg": {"vg_start": 4}}, "endpoints"),
    ({"idvg": {"settling_time": -1}}, "nonnegative"),
    ({"idvg": {"target_current": 0}}, "positive"),
    ({"idvg": {"sweep_mode": "reverse"}}, "single or dual"),
    ({"idvg": {"vd": float("inf")}}, "finite"),
    ({"ispp": {"target": []}}, "nonzero"),
    ({"ispp": {"target": [0.0]}}, "nonzero"),
    ({"ispp": {"target": [1.01, 1.02]}}, "collide"),
    ({"ispp": {"pulse_width": -1}}, "positive"),
    ({"ispp": {"max_cycles": 0}}, "integer"),
    ({"ispp": {"base_voltage": 13}}, "clamp"),
    ({"ispp": {"verify_vg_start": 2}}, "endpoints"),
])
def test_invalid_recipes(recipe, match):
    with pytest.raises(ValueError, match=match):
        resolve_parameters(recipe)


def test_invalid_override_and_hardware_guard():
    with pytest.raises(ValueError, match="require --programming"):
        resolve_parameters(ispp_overrides={"max_cycles": 2})
    with pytest.raises(ValueError, match="positive"):
        resolve_parameters({"idvg": {"target_current": 0}}, idvg_overrides={"target_current": 1e-7})
    with pytest.raises(ValueError, match="hardware acceptance"):
        validate_hardware(resolve_parameters(idvg_overrides={"vd": 0.6}))
    with pytest.raises(ValueError, match="hardware acceptance"):
        validate_hardware(resolve_parameters({"ispp": {"pulse_width": 1e-6}}))
    validate_hardware(resolve_parameters(programming=True, ispp_overrides={"target": [1.5]}))
