import importlib.util
import json
from pathlib import Path

import pytest

from gl_engine.intelligence.prediction_skills import load_registry, summary


def test_registry_measured_states_never_enable_models():
    report = load_registry()
    assert report['overall']['evaluated_skills'] == 10
    assert report['overall']['production_eligible_new_predictive_models'] == 0
    assert report['overall']['actual_contest_rank_calibrated'] is False
    assert len(report['registry_sha256']) == 64
    states = summary()['states']
    assert states['pymoo'] == 'EVALUATED_SYNTHETIC_FIXTURE_PASS'
    assert 'NO_IMPROVEMENT' in states['aeon'][0]
    assert states['hypothesis-generation'] == 'VALIDATED_NON_SCORING_RESEARCH_PLAN'


def test_public_registry_endpoint_and_readiness_summary(monkeypatch):
    pytest.importorskip('boto3')
    monkeypatch.setenv('DATA_BUCKET', 'test')
    monkeypatch.setenv('ARCHIVE_SHA', 'test')
    spec = importlib.util.spec_from_file_location(
        'prediction_skill_handler', Path(__file__).parents[1] / 'infra/aws/research_runtime_handler.py')
    handler = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(handler)
    event = {'httpMethod': 'GET', 'pathParameters': {'proxy': 'prediction-skills/registry'}}
    result = handler.handler(event, None)
    assert result['statusCode'] == 200
    report = json.loads(result['body'])
    assert len(result['body']) < 20000
    assert report['registry_artifact'].startswith('s3://disha11-cricket-data-prod/')
    assert report['production_eligible_new_predictive_models'] == 0
    assert all(skill['active_production_binding'] is False for skill in load_registry()['skills'].values())
    assert handler.handler(dict(event, httpMethod='POST'), None)['statusCode'] == 404
    monkeypatch.setattr(handler, 'manifest', lambda gender, fmt: None)
    readiness = handler.handler({'httpMethod': 'GET', 'pathParameters': {'proxy': 'readiness'}}, None)
    body = json.loads(readiness['body'])
    assert body['prediction_skills']['evaluated_skills'] == 10
    assert body['prediction_skills']['actual_contest_rank_calibrated'] is False
