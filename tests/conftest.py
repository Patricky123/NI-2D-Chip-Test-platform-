from pathlib import Path
import matplotlib
import pytest
matplotlib.use('Agg')

@pytest.fixture
def example_dir():
    return Path(__file__).resolve().parents[1] / 'configs' / 'example'
