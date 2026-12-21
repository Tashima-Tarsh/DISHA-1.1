import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).parents[1] / 'research_skills/top10'
SCRIPTS = ROOT / 'scripts'
sys.path.insert(0, str(SCRIPTS))


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_same_day_history_is_frozen():
    frame = pd.DataFrame({
        'player_id': ['a', 'a', 'a', 'b'],
        'date': ['2026-01-01', '2026-01-01', '2026-01-02', '2026-01-01'],
        'match_id': ['m1', 'm2', 'm3', 'm4'],
        'actual_points_if_nonbowler': [10., 20., 30., 40.],
    })
    tensor = load('run_aeon').temporal_tensor(frame, 'actual_points_if_nonbowler')
    assert tensor[0, 0].sum() == 0
    assert tensor[1, 0].sum() == 0
    assert tensor[2, 0].tolist() == [0.] * 8 + [10., 20.]


def test_shap_reports_actual_point_target_indices():
    for cohort in ('male_T20', 'female_T20'):
        report = json.loads((ROOT / f'evaluation/{cohort}-shap.json').read_text())
        assert report['outputs']['points_if_nonbowler']['candidate_target_index'] == 5
        assert report['outputs']['points_if_bowler']['candidate_target_index'] == 6
        assert report['outputs']['points_if_nonbowler']['max_abs_additivity_error'] < 1e-5
        assert report['outputs']['points_if_bowler']['max_abs_additivity_error'] < 1e-5


def test_timesfm_bounded_scope_and_global_dates():
    for cohort in ('male_T20', 'female_T20'):
        report = json.loads((ROOT / f'evaluation/{cohort}-timesfm.json').read_text())
        assert report['origins'] == 128
        assert report['unique_matches'] > 0
        assert report['date_range'][0] >= '2026-01-01'
        assert report['date_range'][1] <= '2026-12-19'
        assert 'not full-holdout' in report['forecast_origin_scope']


def test_pymc_metadata_matches_short_diagnostic():
    for cohort in ('male_T20', 'female_T20'):
        report = json.loads((ROOT / f'evaluation/{cohort}-pymc.json').read_text())
        assert 'two chains; 80 draws/tune per chain' in report['model']
        assert 'not full production convergence certification' in report['diagnostics']['diagnostic_scope']


def test_optimizer_reported_arguments_are_reproducible():
    report = json.loads((ROOT / 'evaluation/pymoo_report.json').read_text())
    for run in report['nsga_runs']:
        assert run['population_size'] == 64
        assert run['requested_generations'] == 50
    assert report['validation']['same_seed_repeat_final_population_and_front_identical']


def test_registry_is_bounded_summary_not_full_evidence():
    text = (ROOT / 'evaluation/registry.json').read_text()
    assert len(text) < 400000
    assert 'candidate_target_index' in text
    assert 'EVALUATED_LIMITED_SCOPE_NO_PROMOTION' in text
