"""Measured top-ten research capability registry, loaded from immutable JSON.

This module reports evaluation state; it never enables a new predictive model.
"""
import hashlib
import json
from pathlib import Path

SCHEMA = 'disha.prediction-skills.registry.v1'
REGISTRY_PATH = Path(__file__).with_name('prediction_skill_registry.json')


def load_registry():
    raw = REGISTRY_PATH.read_bytes()
    report = json.loads(raw)
    if report.get('schema') != SCHEMA:
        raise ValueError('Unsupported prediction-skill registry schema')
    if report['overall']['production_eligible_new_predictive_models'] != 0:
        raise ValueError('Research registry cannot enable unvalidated production models')
    if report['overall']['actual_contest_rank_calibrated'] is not False:
        raise ValueError('Invalid contest calibration state')
    for name, skill in report['skills'].items():
        if skill.get('active_production_binding') is not False:
            raise ValueError('Research skill has an unexpected production binding: ' + name)
    report['registry_sha256'] = hashlib.sha256(raw).hexdigest()
    return report


def summary():
    registry = load_registry()
    states = {}
    for name, skill in registry['skills'].items():
        if 'status' in skill:
            states[name] = skill['status']
        else:
            states[name] = sorted({cohort['status'] for cohort in skill['cohorts'].values()})
    return {
        'schema': 'disha.prediction-skills.summary.v1',
        'registry_sha256': registry['registry_sha256'],
        'installed_skills': registry['overall']['installed_skills'],
        'evaluated_skills': registry['overall']['evaluated_skills'],
        'states': states,
        'production_eligible_new_predictive_models': 0,
        'bounded_timesfm_candidate_requires_fresh_full_holdout': registry['overall'].get('bounded_timesfm_candidate_requires_fresh_full_holdout', False),
        'evidence_prefix': 's3://disha11-cricket-data-prod/canonical/v1/snapshots/20261221/research-skills/top10/20261221-v1/',
        'registry_artifact': 's3://disha11-cricket-data-prod/canonical/v1/snapshots/20261221/research-skills/top10/20261221-v1/evaluation/registry.json',
        'active_production_binding': False,
        'actual_contest_rank_calibrated': False,
        'guaranteed_future_predictions': False,
    }
