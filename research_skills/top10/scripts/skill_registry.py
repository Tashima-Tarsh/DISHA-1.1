"""Build the measured DISHA top-ten prediction-skill registry."""
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(os.environ.get("DISHA_TOP10_RESULTS", "/opt/disha-training/top10-results"))
S3_ROOT = 's3://disha11-cricket-data-prod/canonical/v1/snapshots/20261221/research-skills/top10/20261221-v1/'


def load(name):
    return json.loads((ROOT / name).read_text())


def classical(cohort, method):
    report = load(f'{cohort}-classical.json')['methods'][method]
    return {
        'status': 'EVALUATED_NO_IMPROVEMENT' if report['status'] == 'NO_IMPROVEMENT' else 'EVALUATED_IMPROVEMENT',
        'selected_variant': report['selected_variant'],
        'baseline': report['baseline'],
        'incumbent_candidate': report['incumbent_candidate'],
        'chosen_test': report['variants'][report['selected_variant']]['test'],
        'delta': report['chosen_delta'],
    }


def pymc(cohort):
    report = load(f'{cohort}-pymc.json')
    return {
        'status': 'EVALUATED_NO_IMPROVEMENT_DIAGNOSTIC_ONLY',
        'incumbent_candidate': report['incumbent_candidate'],
        'candidate': report['candidate'],
        'delta_vs_incumbent': report['delta_vs_incumbent'],
        'diagnostics': report['diagnostics'],
        'limitations': ['Short chains and maximum-tree-depth warnings; no convergence certification.', 'No production activation.'],
    }


def aeon(cohort):
    report = load(f'{cohort}-aeon.json')
    return {
        'status': 'EVALUATED_NO_IMPROVEMENT',
        'incumbent_candidate': report['incumbent_candidate'],
        'candidate': report['candidate'],
        'delta_vs_incumbent': report['delta_vs_incumbent'],
        'algorithm': report['algorithm'],
    }


def timesfm(cohort):
    report = load(f'{cohort}-timesfm.json')
    return {
        'status': 'EVALUATED_LIMITED_SCOPE_NO_PROMOTION' if report['status'] == 'IMPROVES_V2_NONBOWLER' else 'EVALUATED_NO_IMPROVEMENT_LIMITED_SCOPE',
        'incumbent_candidate': report['incumbent_candidate'],
        'candidate': report['candidate'],
        'delta_vs_incumbent': report['delta_vs_incumbent'],
        'origins': report['origins'],
        'unique_matches': report['unique_matches'],
        'date_range': report['date_range'],
        'validation_scope': 'Bounded recent-origin evaluation only; not full-holdout or production qualification',
        'revision': report['revision'],
        'checkpoint_sha256': report['checkpoint_sha256'],
        'forecast_origin_scope': report['forecast_origin_scope'],
    }


def shap(cohort):
    report = load(f'{cohort}-shap.json')
    return {
        'status': 'EVALUATED_ADDITIVITY_VERIFIED',
        'outputs': report['outputs'],
        'background': report['background'],
        'explanation_rows': report['explanation_rows'],
        'interpretation': 'Attribution under independent feature masking, not causality or prediction improvement.',
    }


def registry():
    skills = {
        'pymc': {
            'rank': 1,
            'capability': 'Bayesian residual modelling and uncertainty diagnostics',
            'cohorts': {c: pymc(c) for c in ('male_T20', 'female_T20')},
            'production_eligible': False,
        },
        'aeon': {
            'rank': 2,
            'capability': 'Sequential point-history pattern modelling',
            'cohorts': {c: aeon(c) for c in ('male_T20', 'female_T20')},
            'production_eligible': False,
        },
        'timesfm-forecasting': {
            'rank': 3,
            'capability': 'Zero-shot univariate forecasting with quantiles',
            'cohorts': {c: timesfm(c) for c in ('male_T20', 'female_T20')},
            'checkpoint_smoke': load('timesfm-smoke.json'),
            'production_eligible': False,
        },
        'scikit-learn': {
            'rank': 4,
            'capability': 'Chronological role-conditional predictive modelling',
            'cohorts': {c: classical(c, 'scikit_learn') for c in ('male_T20', 'female_T20')},
            'production_eligible': False,
            'note': 'Existing V2 candidate improves its empirical recent-history baseline but remains research-only; added residual model did not improve it.',
        },
        'statsmodels': {
            'rank': 5,
            'capability': 'Statistical residual modelling and inference',
            'cohorts': {c: classical(c, 'statsmodels') for c in ('male_T20', 'female_T20')},
            'production_eligible': False,
        },
        'hypogenic': {
            'rank': 6,
            'capability': 'Hypothesis-bank generation and local evaluation workflows',
            'status': 'INSTALLED_LOCAL_TOOLS_AND_DETERMINISTIC_UPSTREAM_SMOKE',
            'genuine_llm_generation': False,
            'upstream_smoke': load('hypotheses/hypogenic/reports/upstream-smoke-metadata.json'),
            'local_validation': {
                'dataset_audit': load('hypotheses/hypogenic/reports/dataset-audit.json'),
                'bank_inspection': load('hypotheses/hypogenic/reports/upstream-bank-inspection.json'),
                'result_inspection': load('hypotheses/hypogenic/reports/upstream-result-inspection.json'),
                'metric_report': load('hypotheses/hypogenic/reports/upstream-metric-report.json'),
            },
            'prerequisites_for_genuine_run': ['Explicitly approved reviewed local text-generation model or provider/model approval', 'Compatible local wrapper/runtime with immutable model fingerprint', 'Frozen train/validation/test split and reviewed cost/privacy policy'],
            'production_eligible': False,
        },
        'pymoo': {
            'rank': 7,
            'capability': 'Constrained multi-objective lineup and C/VC optimization',
            'report': load('pymoo-shap/pymoo_report.json'),
            'status': 'EVALUATED_SYNTHETIC_FIXTURE_PASS',
            'production_eligible': False,
        },
        'torch-geometric': {
            'rank': 8,
            'capability': 'Chronological batter-bowler interaction graph regression',
            'report': load('torch-geometric.json'),
            'status': 'EVALUATED_NO_IMPROVEMENT',
            'production_eligible': False,
        },
        'shap': {
            'rank': 9,
            'capability': 'Exact V2 prediction attribution with additivity validation',
            'cohorts': {c: shap(c) for c in ('male_T20', 'female_T20')},
            'production_eligible': False,
            'note': 'Explainability artifact only; no predictive improvement or causal claim.',
        },
        'hypothesis-generation': {
            'rank': 10,
            'capability': 'Evidence-bounded rival hypotheses and falsification plans',
            'status': 'VALIDATED_NON_SCORING_RESEARCH_PLAN',
            'plan': load('hypotheses/hypothesis-generation/hypothesis-record.json'),
            'validation': {
                name: load(f'hypotheses/hypothesis-generation/{name}-validation.json')
                for name in ('schema', 'matrix', 'controls', 'operationalization', 'ledger')
            },
            'confirmation_requirement': 'New eligible matches strictly after 2026-12-19 with a frozen evaluation plan; existing results remain exploratory.',
            'production_eligible': False,
        },
    }
    for name, skill in skills.items():
        skill['evidence_prefix'] = S3_ROOT
        skill['active_production_binding'] = False
        skill['actual_contest_rank_calibrated'] = False
    return {
        'schema': 'disha.prediction-skills.registry.v1',
        'source_repository': 'K-Dense-AI/Scientific-Agent-Skills',
        'source_revision': 'e4e38c16181e688f379e7fbe287a9fae882b447d',
        'registry_scope': 'Measured research capabilities; not a ranking of predictive accuracy',
        'current_v2_candidate': {
            'candidate_sha256': '4be8790613009fa0eb36ea1e6b98f6dd8c40b94efe3a23e858686c7f3582b6e9',
            'feature_sha256': '73bb30e2469b4bb710ccd7e4946e0a9fabbb1c7c599d94ed2f15aa54d53aac52',
            'research_only': True,
            'active_production_binding': False,
        },
        'skills': skills,
        'overall': {
            'installed_skills': 10,
            'evaluated_skills': 10,
            'production_eligible_new_predictive_models': 0,
            'bounded_timesfm_candidate_requires_fresh_full_holdout': True,
            'current_lambda_model_configuration_changed': False,
            'actual_contest_rank_calibrated': False,
            'guaranteed_future_predictions': False,
        },
    }


if __name__ == '__main__':
    output = ROOT / 'registry.json'
    output.write_text(json.dumps(registry(), indent=2, allow_nan=False) + '\n')
    print('registry', output, 'sha256', hashlib.sha256(output.read_bytes()).hexdigest())
