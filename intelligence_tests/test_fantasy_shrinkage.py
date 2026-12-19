import hashlib
import json

import numpy as np
import pytest

from gl_engine.intelligence.fantasy_shrinkage import apply_shrinkage, load_shrinkage


def artifact(tmp_path, **overrides):
    value = {
        'version': 'disha.fantasy-shrinkage.artifact.v1',
        'status': 'DEVELOPMENT_ONLY_NOT_INDEPENDENT',
        'cutoff': '2026-01-01',
        'method': 'FIXED_50_PERCENT_SIMULATION_SHRINKAGE',
        'blend': .5, 'half_life_days': 730, 'population_pseudo_appearances': 5,
        'scoring_scope': 'ALL_BAT_RECONSTRUCTION_INDIRECT_RUN_OUT_APPROXIMATION',
        'players': {'01234567': [[100., 1.]] * 10, '89abcdef': [[100., 1.]]},
        'population': [[30., 1.], [30., 1.]],
    }
    value.update(overrides)
    path = tmp_path / 'shrinkage.json'
    path.write_text(json.dumps(value))
    return path


def test_opt_in_shrinkage_preserves_samples_and_requires_valid_artifact(tmp_path):
    path = artifact(tmp_path)
    loaded = load_shrinkage(path, expected_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    ids = ['01234567'] + [f'{i:08x}' for i in range(1, 22)]
    samples = np.full((64, 22), 50.)
    result = apply_shrinkage(samples, ids, loaded)
    assert result['01234567']['mean'] > result[ids[1]]['mean']
    assert result['01234567']['median'] > result[ids[1]]['median']
    assert np.array_equal(samples, np.full((64, 22), 50.))
    with pytest.raises(ValueError, match='digest mismatch'):
        load_shrinkage(path, expected_sha256='0' * 64)
    with pytest.raises(ValueError, match='scoring scope'):
        load_shrinkage(artifact(tmp_path, scoring_scope='UNKNOWN'))


    assert np.array_equal(samples, np.full((64, 22), 50.))
    sparse = apply_shrinkage(samples, ['89abcdef'] + ids[1:], loaded)
    assert np.isfinite(sparse['89abcdef']['mean'])


def test_invalid_history_is_rejected(tmp_path):
    with pytest.raises(ValueError, match='Invalid population'):
        load_shrinkage(artifact(tmp_path, population=[[30., -1.], [30., 1.]]))
    with pytest.raises(ValueError, match='cutoff'):
        load_shrinkage(artifact(tmp_path, cutoff=''))
