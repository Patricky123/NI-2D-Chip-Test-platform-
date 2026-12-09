import numpy as np
import pytest
from chiptest.analysis.threshold import extract_threshold_voltage
from chiptest.workflow.screening import passes_screening


def test_constant_current_legacy_interpolation():
    data = dict(vg=np.array([0., .5, 1., 1.5]), id=np.array([.5, .9, 1.3, 1.7])*1e-7, sweep_type='single', cycle=0)
    assert extract_threshold_voltage(data) == pytest.approx(.625)


def test_screening_uses_last_forward_not_reverse():
    data = dict(sweep_type='dual', forward_points=2, id=[0., 120e-9, 0., 0.])
    assert passes_screening(data)
    data['id'][1] = 50e-9
    assert not passes_screening(data)
