import hashlib
import json

import numpy as np
import pytest

import gl_engine.intelligence.fantasy_shrinkage as fs
from gl_engine.intelligence.fantasy_shrinkage import apply_shrinkage, load_shrinkage, BBL_ARCHIVE_SHA256, BBL_FOLD_REPORT_SHA256


@pytest.fixture
def fold_digest(monkeypatch):
    monkeypatch.setattr(fs, "BBL_FOLD_TRAINING_IDS_SHA256",
                        hashlib.sha256(json.dumps(["1493238"]).encode()).hexdigest())


def artifact(tmp_path, **overrides):
    value = {
        'version': 'disha.fantasy-shrinkage.artifact.v2',
        'status': 'DEVELOPMENT_ONLY_NOT_INDEPENDENT',
        'cutoff': '2026-01-01', 'competition': 'BBL', 'gender': 'male', 'format': 'T20',
        'method': 'FIXED_50_PERCENT_SIMULATION_SHRINKAGE',
        'blend': .5, 'half_life_days': 730, 'population_pseudo_appearances': 5,
        'scoring_scope': 'ALL_BAT_RECONSTRUCTION_INDIRECT_RUN_OUT_APPROXIMATION',
        'archive_sha256': BBL_ARCHIVE_SHA256, 'fold_report_sha256': BBL_FOLD_REPORT_SHA256,
        'training_match_ids_sha256': hashlib.sha256(json.dumps(['1493238']).encode()).hexdigest(),
        'training_match_count': 1, 'training_match_ids': ['1493238'],
        'fold_training_ids': ['1493238'],
        'players': {'01234567': [[100., 1., '2025-12-14', '1493238']] * 10,
                    '89abcdef': [[100., 1., '2025-12-14', '1493238']]},
        'population': [[30., 1., '2025-12-14', '1493238'], [30., 1., '2025-12-14', '1493238']],
    }
    value.update(overrides)
    path = tmp_path / 'shrinkage.json'
    path.write_text(json.dumps(value))
    return path


def load(path):
    return load_shrinkage(path, expected_sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def test_opt_in_shrinkage_preserves_samples_and_requires_valid_artifact(tmp_path, fold_digest):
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
        load(artifact(tmp_path, scoring_scope='UNKNOWN'))


    assert np.array_equal(samples, np.full((64, 22), 50.))
    sparse = apply_shrinkage(samples, ['89abcdef'] + ids[1:], loaded)
    assert np.isfinite(sparse['89abcdef']['mean'])


def test_invalid_history_is_rejected(tmp_path, fold_digest, monkeypatch):
    with pytest.raises(ValueError, match='Invalid population'):
        load(artifact(tmp_path, population=[[30., -1., '2025-12-14', '1493238'], [30., 1., '2025-12-14', '1493238']]))
    with pytest.raises(ValueError, match='cutoff'):
        load(artifact(tmp_path, cutoff=''))
    with pytest.raises(ValueError, match='required'):
        load_shrinkage(artifact(tmp_path), expected_sha256=None)
    with pytest.raises(ValueError, match='cohort'):
        load(artifact(tmp_path, competition='IPL'))
    with pytest.raises(ValueError, match='archive binding'):
        load(artifact(tmp_path, archive_sha256='a' * 64))
    with pytest.raises(ValueError, match='before cutoff'):
        load(artifact(tmp_path, players={'01234567': [[100., 1., '2026-01-01', '1493238']]}))
    with monkeypatch.context() as override:
        override.setattr(fs, "BBL_FOLD_TRAINING_IDS_SHA256",
                         hashlib.sha256(json.dumps(["9999999"]).encode()).hexdigest())
        with pytest.raises(ValueError, match='outside pinned fold'):
            load(artifact(tmp_path, fold_training_ids=["9999999"]))
