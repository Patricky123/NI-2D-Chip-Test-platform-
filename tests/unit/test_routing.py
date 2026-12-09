import csv
import shutil
import pytest
from chiptest.workflow.runner import plan


def test_resolve_legacy_mapping(example_dir):
    configs = plan(example_dir, programming=True)
    assert len(configs) == 2
    assert configs[0]['test_port_config']['WL']['output_channel'] == 'c2'
    assert configs[0]['off_wl_config']['SIM_MX']['output_channels'] == ['c3']
    assert configs[1]['off_wl_config']['SIM_MX']['output_channels'] == ['c2']


def test_missing_awg_route(example_dir, tmp_path):
    shutil.copytree(example_dir, tmp_path / 'configs')
    d = tmp_path / 'configs'
    f = d / 'instrument_switch_map.csv'
    with f.open() as fh:
        rows = list(csv.DictReader(fh))
    with f.open('w', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(row for row in rows if row['channel'] != 'SIM_AWG:ch1')
    assert plan(d, programming=False)[0]['test_port_config']['BL']['waveform_drain_input'] is None
    with pytest.raises(ValueError, match='Missing independent'):
        plan(d, programming=True)


def test_duplicate_instrument_map(example_dir, tmp_path):
    shutil.copytree(example_dir, tmp_path / 'configs')
    f = tmp_path / 'configs' / 'instrument_switch_map.csv'
    with f.open('a') as fh:
        fh.write('SIM:SOURCE,SIM_MX,r0\n')
    with pytest.raises(ValueError, match='重复'):
        plan(tmp_path / 'configs')


def test_duplicate_selection(example_dir):
    with pytest.raises(ValueError, match='duplicate'):
        plan(example_dir, [0, 0])
