import importlib.util
import json
from pathlib import Path

import pytest

from gl_engine.intelligence.contest_probability import evaluate_forecast, forecast_artifact
from gl_engine.intelligence.contest_outcome import entry_ids_digest


def test_saved_forecast_and_actual_evaluation_runtime_contract(monkeypatch):
    pytest.importorskip('boto3')
    monkeypatch.setenv('DATA_BUCKET', 'test')
    monkeypatch.setenv('ARCHIVE_SHA', 'test')
    spec = importlib.util.spec_from_file_location(
        'contest_probability_handler', Path(__file__).parents[1] / 'infra/aws/research_runtime_handler.py')
    handler = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(handler)
    ids = [str(i) for i in range(11)]
    analysis = {'kind': 'analysis', 'record_id': 'analysis1', 'match_id': 'match1',
                'recorded_at': '2026-01-01T08:00:00Z'}
    team = {'kind': 'team', 'record_id': 'team1', 'forecast_id': 'analysis1',
            'match_id': 'match1', 'recorded_at': '2026-01-01T09:00:00Z',
            'request': {'mode': 'GL_JOINT', 'rules': {'captain_multiplier': 2, 'vice_multiplier': 1.5},
                        'contest_lock_at': '2026-01-01T10:00:00Z',
                        'contest_simulation': {'spots': 3, 'seed': 42}},
            'report': {'constraints_verified': True, 'players': [{'id': pid} for pid in ids],
                       'captain': ids[0], 'vice_captain': ids[1],
                       'modeled_rank_estimate': {
                           'status': 'MODELED_FULL_CONTEST_NOT_OBSERVED_OR_CALIBRATED',
                           'contest_spots': 3, 'generated_opponent_entries': 2,
                           'scenario_partition': 'AUDIT_ONLY', 'selection_and_audit_fields_independent': True,
                           'sole_rank_one_frequency': .25, 'tied_rank_one_frequency': .125,
                           'top_5_frequency': 1.0, 'top_10_frequency': 1.0,
                           'top_1_percent_frequency': .375, 'expected_rank': 2.0}}}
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
    def save(*args, **kwargs):
        saved.append((args, kwargs))
        return {'record_id': 'result1', 'recorded_at': '2026-01-01T15:01:00Z', 'kind': args[3] if len(args) > 3 else 'result'}
    monkeypatch.setattr(handler.research_records, 'save', save)
    import gl_engine.intelligence.contest_field as contest_field
    monkeypatch.setattr(contest_field, 'store_evidence', lambda *args, **kwargs: {'sha256': 'a' * 64, 'bytes': 1})
    result = handler.handler({'httpMethod': 'POST', 'pathParameters': {'proxy': 'actual-result'},
                              'requestContext': {'authorizer': {'claims': {'sub': '12345678-1234-1234-1234-123456789abc'}}},
                              'body': json.dumps({'team_record_id': 'team1', 'evidence': evidence})}, None)
    if result['statusCode'] != 200:
        print(result)
    assert result['statusCode'] == 200
    body = json.loads(result['body'])
    assert body['rank'] == 1
    assert body['probability_evaluation']['metrics']['sole_first']['brier'] == .5625
    assert body['probability_evaluation']['metrics']['top_1_percent']['brier'] == .390625
    assert body['probability_evaluation']['actual_outcomes']['top_10'] is True
    assert body['evaluation_storage']['kind'] == 'evaluation'
    assert body['probability_evaluation']['actual_contest_rank_calibrated'] is False
    assert body['probability_evaluation']['guaranteed_future_rank_one'] is False
    assert saved


def test_observed_field_forecast_requires_explicit_lock_timestamp():
    analysis = {'kind': 'analysis', 'record_id': 'a', 'match_id': 'm', 'recorded_at': '2026-01-01T08:00:00Z'}
    team = {'kind': 'team', 'record_id': 't', 'forecast_id': 'a', 'match_id': 'm',
            'recorded_at': '2026-01-01T09:00:00Z',
            'request': {'contest_field_evidence': {'target_entry_id': 'mine', 'entry_ids_sha256': entry_ids_digest(['mine', 'opp1', 'opp2'])}},
            'report': {'players': [{'id': str(i)} for i in range(11)], 'captain': '0', 'vice_captain': '1',
                       'rank_estimate': {'scenario_partition': 'AUDIT_ONLY', 'expected_entries': 3,
                                         'field_coverage': 'CALLER_ATTESTED_COUNT_MATCH',
                                         'sole_rank_one_probability': .25, 'tied_first_probability': .125,
                                         'top_5_probability': 1.0,
                                         'probabilities': {'top_10': {'probability': 1.0}, 'top_1_percent': {'probability': .375}}}}
}
    forecast = forecast_artifact(team, analysis, mode='OBSERVED_CONTEST_FIELD',
                                 contest_lock_at='2026-01-01T10:00:00Z', expected_entries=3)
    result = evaluate_forecast(forecast, result_at='2026-01-01T15:00:00Z', result_source='synthetic completed leaderboard',
                                target_entry_id='mine', entries=[{'entry_id': 'mine', 'actual_points': 125},
                                                                 {'entry_id': 'opp1', 'actual_points': 100},
                                                                 {'entry_id': 'opp2', 'actual_points': 124}])
    assert result['actual_rank'] == 1
    assert result['metrics']['top_1_percent']['log_loss'] == -__import__('math').log(.375)

