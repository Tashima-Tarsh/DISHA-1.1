import json

import numpy as np
import pytest

from gl_engine.intelligence import delivery
from gl_engine.intelligence.evaluation import match_bootstrap_log_loss
from test_delivery_training import archive


def test_bootstrap_resamples_delivery_denominator():
    labels = [0] * 4
    result = match_bootstrap_log_loss([[.8, .2]] * 4, labels, ['a', 'a', 'a', 'b'],
                                      [[.5, .5]] * 4, repetitions=100)
    assert result['ci95'] == pytest.approx([np.log(.5 / .8)] * 2)


@pytest.mark.parametrize('labels,rows', [([0, 1], [[1., .5], [.5, .5]]),
                                        ([.2, 1], [[.5, .5]] * 2)])
def test_reject_invalid_evaluation(labels, rows):
    with pytest.raises(ValueError):
        match_bootstrap_log_loss(rows, labels, ['a', 'b'], [[.5, .5]] * 2)


def test_scorecard_created_at_split_cannot_inform_prior_fit(tmp_path):
    root = archive(tmp_path)
    doc = json.loads((root / '0.json').read_text())
    doc['meta'] = {'created': '2024-02-01'}
    doc['info']['dates'] = ['2024-01-03']
    (root / 'late.json').write_text(json.dumps(doc))
    result = delivery.train(root, gender='male', min_rows=9,
                            train_end='2024-02-01', calibration_end='2024-03-01')
    assert result['counts']['train'] == 27
    assert result['excluded_boundary_matches'] == 1


def test_batch_cache_matches_scalar_and_isolates_context(tmp_path, monkeypatch):
    root = archive(tmp_path)
    for file in root.glob('*.json'):
        doc = json.loads(file.read_text())
        doc['info']['venue'] = ' Test '
        file.write_text(json.dumps(doc))
    artifact = delivery.train(root, gender='male', min_rows=9, contextual=True)
    for i, phase in enumerate(delivery.PHASES):
        artifact['coef'][0][artifact['features'].index('venue_phase=test|' + phase)] = i
    scalar = delivery.DeliveryModel(artifact)
    batch = delivery.DeliveryModel(artifact)
    batter, bowler = 'aaaa0001', 'bbbb0002'
    expected = {(phase, hit): scalar(batter_id=batter, bowler_id=bowler, phase=phase,
                                     free_hit=hit, venue='test', innings=1)
                for phase in delivery.PHASES for hit in (False, True)}
    calls = []
    original = delivery._probabilities

    def count(z, hits, temp):
        calls.append(len(z))
        return original(z, hits, temp)

    monkeypatch.setattr(delivery, '_probabilities', count)
    batch.prime_innings([batter], [bowler], venue=' Test ', innings=1)
    for (phase, hit), p in expected.items():
        actual = batch(batter_id=batter, bowler_id=bowler, phase=phase,
                       free_hit=hit, venue='test', innings=1)
        np.testing.assert_allclose(actual, p)
        assert not actual.flags.writeable
    assert len({expected[phase, False][0] for phase in delivery.PHASES}) == 3
    assert calls == [6]
    batch.prime_innings([batter], [bowler], venue='test', innings=2)
    assert calls == [6, 6]
    with pytest.raises(ValueError, match='coverage'):
        batch.prime_innings(['unknown'], [bowler], venue='test', innings=1)
