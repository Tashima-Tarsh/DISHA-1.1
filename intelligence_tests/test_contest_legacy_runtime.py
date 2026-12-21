import importlib.util
import json
from pathlib import Path

import pytest


def test_legacy_modeled_team_with_lock_reconciles_without_probability_evaluation(monkeypatch):
    pytest.importorskip('boto3')
    monkeypatch.setenv('DATA_BUCKET', 'test')
    monkeypatch.setenv('ARCHIVE_SHA', 'test')
    spec = importlib.util.spec_from_file_location(
        'contest_legacy_handler', Path(__file__).parents[1] / 'infra/aws/research_runtime_handler.py')
    handler = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(handler)
    ids = [str(i) for i in range(11)]
    analysis = {'kind': 'analysis', 'record_id': 'analysis1', 'match_id': 'match1',
                'recorded_at': '2026-01-01T08:00:00Z'}
    team = {'kind': 'team', 'record_id': 'team1', 'forecast_id': 'analysis1', 'match_id': 'match1',
            'recorded_at': '2026-01-01T09:00:00Z',
            'request': {'mode': 'GL_JOINT', 'rules': {'captain_multiplier': 2, 'vice_multiplier': 1.5},
                        'contest_lock_at': '2026-01-01T10:00:00Z',
                        'contest_simulation': {'spots': 3, 'seed': 42}},
            'report': {'constraints_verified': True, 'players': [{'id': pid} for pid in ids],
                       'captain': ids[0], 'vice_captain': ids[1],
                       'modeled_rank_estimate': {
                           'status': 'MODELED_FULL_CONTEST_NOT_OBSERVED_OR_CALIBRATED',
                           'contest_spots': 3, 'generated_opponent_entries': 2,
                           'scenario_partition': 'AUDIT_ONLY', 'selection_and_audit_fields_independent': True,
                           'sole_rank_one_frequency': .25, 'tied_rank_one_frequency': .125}}}
    evidence = {'platform': 'Dream11', 'contest_id': 'synthetic-contest', 'match_id': 'match1',
                'contest_lock_at': '2026-01-01T10:00:00Z', 'result_at': '2026-01-01T15:00:00Z',
                'result_source': 'synthetic completed leaderboard', 'target_entry_id': 'mine',
                'expected_entries': 3,
                'target_lineup': {'player_ids': ids, 'captain_id': ids[0], 'vice_captain_id': ids[1]},
                'player_points': {pid: 10 for pid in ids},
                'entries': [{'entry_id': 'mine', 'actual_points': 125},
                            {'entry_id': 'opp1', 'actual_points': 100},
                            {'entry_id': 'opp2', 'actual_points': 124}]}
    saved = []
    monkeypatch.setattr(handler.research_records, 'load', lambda s3, bucket, owner, rid: team if rid == 'team1' else analysis)
    monkeypatch.setattr(handler.research_records, 'save', lambda *args, **kwargs: saved.append((args, kwargs)) or {'record_id': 'result1', 'recorded_at': '2026-01-01T15:01:00Z', 'kind': args[3]})
    import gl_engine.intelligence.contest_field as contest_field
    monkeypatch.setattr(contest_field, 'store_evidence', lambda *args, **kwargs: {'sha256': 'a' * 64, 'bytes': 1})
    response = handler.handler({'httpMethod': 'POST', 'pathParameters': {'proxy': 'actual-result'},
                                'requestContext': {'authorizer': {'claims': {'sub': '12345678-1234-1234-1234-123456789abc'}}},
                                'body': json.dumps({'team_record_id': 'team1', 'evidence': evidence})}, None)
    assert response['statusCode'] == 200, response
    body = json.loads(response['body'])
    assert body['rank'] == 1
    assert body['calibration']['sole_brier'] == .5625
    assert body['calibration']['tied_brier'] == .015625
    assert body['calibration']['top_10_brier'] is None
    assert body['calibration']['top_1_percent_brier'] is None
    assert 'probability_evaluation' not in body
    assert 'evaluation_storage' not in body
    assert saved
