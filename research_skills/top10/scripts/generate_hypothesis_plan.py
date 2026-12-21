"""Create evidence-bounded rival hypotheses and validate them locally.

All candidates remain non-scoring research proposals. No real match outcome is
rewritten as an a priori prediction; confirmation requires a future cohort.
"""
import csv
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
K = Path(os.environ.get("KDENSE_HYPOTHESIS_SCRIPTS", "/opt/disha-training/kdense/skills/hypothesis-generation/scripts"))
OUT = ROOT / 'hypothesis-generation'
OUT.mkdir(parents=True, exist_ok=True)

observed = {
    'v2_male_T20_mae': [34.56512434649316, 33.68202042176814],
    'v2_female_T20_mae': [30.757889412265023, 29.562497399914808],
    'male_T20_fielding_blend': 0.0,
    'male_T20_fielding_mae': 4.447855153851978,
    'female_calibrated_team_total_mae': [36.753125, 43.14125],
    'male_calibrated_team_total_mae': [29.835000000000004, 30.689285714285713],
    'it20_indexed': 320,
    'it20_in_features': 296,
    'contest_rank_calibration': 'NOT_ESTABLISHED',
}
(OUT / 'observed-evidence.json').write_text(json.dumps({
    'schema': 'disha.hypothesis.observed-evidence.v1',
    'inspection_cutoff': '2026-12-19',
    'evidence_status': 'Retrospective research metrics, not untouched confirmation',
    'observations': observed,
    'limitations': [
        'V2 targets are role-conditional reconstructed points, not verified platform actual points.',
        'The wrapper comparison has a fresh paired simulator run; its predecessor had a different marginal correction.',
        'Existing 2026 matches have already informed analysis and cannot serve as untouched confirmation.',
        'Actual contest identity, complete leaderboard and matching frozen pre-lock forecasts are missing.',
    ],
}, indent=2) + '\n')

record = {
    'schema_version': '2.0',
    'project_id': 'DISHA-TOP10-20261221',
    'status': 'draft',
    'updated_on': '2026-12-21',
    'human_owner': 'DISHA accountable human model owner; scientific review pending',
    'observation': {
        'statement': 'V2 improved reconstructed conditional point MAE on the recorded holdout, while fielding and some simulator calibration components did not improve.',
        'provenance': 'Immutable V2 feature/candidate artifacts and paired simulator/delivery evaluation in S3.',
        'source_ids': ['SRC-V2', 'SRC-CALIBRATION'],
        'uncertainties': ['Temporal drift, selection/replay exclusions, inferred roles, reconstructed points and small calibration cohorts.'],
    },
    'research_question': {
        'statement': 'Which candidate mechanisms explain residual errors and can be tested prospectively without hardcoding match outcomes?',
        'framework': 'Domain-specific prediction and diagnostic comparison',
        'question_type': 'predictive',
        'population_or_system': 'Future eligible T20 player-match observations and separately identified future simulator fixtures',
        'intervention_or_exposure': 'Fixed candidate model or calibration component evaluated against its incumbent',
        'comparator': 'Exact incumbent V2 or raw simulator with identical chronological inputs and seeds',
        'outcome': 'Chronological MAE/RMSE, interval coverage/score and predeclared delivery-level log loss/Brier',
        'timeframe': 'New matches strictly after 2026-12-19, locked before evaluation',
    },
    'hypotheses': [
        {
            'hypothesis_id': 'H1', 'statement': 'Historical role-conditional and contextual features improve future conditional point prediction when fitted chronologically.',
            'mechanism': 'Past opportunity, opponent, venue and innings-order histories provide stable predictive information under comparable match conditions.',
            'status': 'candidate', 'source_ids': ['SRC-V2'],
            'assumptions': ['Replay identities and starting-XI reconstruction remain valid and comparable to future inputs.'],
            'boundary_conditions': ['Only supported formats/cohorts and reconstructed point targets; no contest rank or actual platform points.'],
            'uncertainties': ['Drift, missing participants, inferred roles and changing competition formats may reduce transportability.'],
            'prediction_ids': ['P1'], 'rival_hypothesis_ids': ['H2', 'H3'],
        },
        {
            'hypothesis_id': 'H2', 'statement': 'Fielding remains weak because the current opportunity representation and run-out reconstruction omit necessary event context.',
            'mechanism': 'Missing directness/participant attribution and role uncertainty prevent fielding features from learning a reliable correction.',
            'status': 'candidate', 'source_ids': ['SRC-V2'],
            'assumptions': ['Source fielding labels are sufficiently comparable for retrospective diagnostics.'],
            'boundary_conditions': ['Diagnostic target only; not a causal estimate or certified fielding model.'],
            'uncertainties': ['The same pattern may instead be irreducible variation or selection effects.'],
            'prediction_ids': ['P2'], 'rival_hypothesis_ids': ['H1', 'H3'],
        },
        {
            'hypothesis_id': 'H3', 'statement': 'Calibration failures arise from temporal distribution shift rather than probability arithmetic alone.',
            'mechanism': 'Pre-cutoff phase rates and residuals do not remain stationary across seasons, formats and venues.',
            'status': 'candidate', 'source_ids': ['SRC-CALIBRATION'],
            'assumptions': ['Paired seeds, simulator inputs and chronological split identity are preserved.'],
            'boundary_conditions': ['Research simulator only; no causal weather, venue or player-effect attribution.'],
            'uncertainties': ['Sparse fit cohorts, sampling noise and lineup selection may mimic temporal drift.'],
            'prediction_ids': ['P3'], 'rival_hypothesis_ids': ['H1', 'H2'],
        },
        {
            'hypothesis_id': 'H4', 'statement': 'Replacement-aware XI reconstruction recovers eligible modern IPL/ILT20 examples without future-participant leakage.',
            'mechanism': 'Explicit recorded replacement chains distinguish starters from incoming substitutes for target and history construction.',
            'status': 'candidate', 'source_ids': ['SRC-V2'],
            'assumptions': ['Recorded replacements are complete, chronologically valid and source identities are stable.'],
            'boundary_conditions': ['Historical reconstruction only; future substitutes are never candidate predictions.'],
            'uncertainties': ['Unrecorded participants and substitution rules can invalidate reconstruction.'],
            'prediction_ids': ['P4'], 'rival_hypothesis_ids': ['H1', 'H3'],
        },
    ],
    'causal_estimands': [],
    'predictions': [
        {
            'prediction_id': 'P1', 'hypothesis_id': 'H1',
            'statement': 'Frozen V2 will have lower conditional point MAE than its empirical recent-history baseline on a future locked cohort.',
            'observable': 'Paired conditional point errors per future match.',
            'conditions': 'Same artifact, feature construction, eligibility, scoring and split protocol; no refitting on future holdout.',
            'expected_pattern': 'Match-clustered MAE delta remains negative with a reported uncertainty interval.',
            'falsifier': 'Candidate MAE is not lower than the incumbent baseline under the locked protocol.',
            'rival_hypothesis_ids': ['H2', 'H3'],
            'measurement_ids': ['M-POINTS', 'M-IDENTITY'], 'analysis_ids': ['A1'],
        },
        {
            'prediction_id': 'P2', 'hypothesis_id': 'H2',
            'statement': 'A fielding-specific residual audit will expose systematic missing event/role structure rather than a general point-model correction.',
            'observable': 'Fielding residual distributions by dismissal type, participant attribution and prior role.',
            'conditions': 'Replay participant and directness evidence is complete and supplied before target evaluation.',
            'expected_pattern': 'Residuals vary systematically by documented reconstruction limitations.',
            'falsifier': 'Complete reconstructed fielding outcomes show no systematic association with documented limitations beyond sampling uncertainty.',
            'rival_hypothesis_ids': ['H1', 'H3'],
            'measurement_ids': ['M-FIELDING'], 'analysis_ids': ['A2'],
        },
        {
            'prediction_id': 'P3', 'hypothesis_id': 'H3',
            'statement': 'Forward-only calibration fitted on later data will transport differently from pre-2025 phase calibration on a fresh cohort.',
            'observable': 'Paired team totals, delivery log loss/Brier, interval coverage and interval scores by season.',
            'conditions': 'Identical raw simulator, seed, target match inputs and separately fitted calibration window; no test tuning.',
            'expected_pattern': 'Performance differences vary across chronological periods, supporting nonstationarity.',
            'falsifier': 'The pre-2025 correction performs consistently across all future periods and does not worsen the locked primary metrics.',
            'rival_hypothesis_ids': ['H1', 'H2'],
            'measurement_ids': ['M-SIMULATOR', 'M-TIME'], 'analysis_ids': ['A3'],
        },
        {
            'prediction_id': 'P4', 'hypothesis_id': 'H4',
            'statement': 'The frozen replacement-aware trainer will preserve exact starter counts and exclude incoming replacement IDs from each feature row.',
            'observable': 'Match-level source participants, reconstructed starters, replacement chains and generated player rows.',
            'conditions': 'Source records contain explicit replacement metadata and source identity checks pass.',
            'expected_pattern': 'Each eligible match contributes exactly 22 distinct starter IDs; incoming replacements are excluded from prediction rows.',
            'falsifier': 'An incoming replacement appears as a starter in the target feature row, or the exact 22-starter constraint fails without explicit exclusion.',
            'rival_hypothesis_ids': ['H1', 'H3'],
            'measurement_ids': ['M-IDENTITY'], 'analysis_ids': ['A4'],
        },
    ],
    'alternative_explanations': [
        {'alternative_id': 'ALT1', 'statement': 'Differences are caused by retrospective eligibility selection or unrecorded participant metadata.', 'linked_hypothesis_ids': ['H1', 'H2', 'H3', 'H4'], 'risk_types': ['selection_bias', 'measurement_bias'], 'discriminating_prediction_ids': ['P1', 'P4']},
        {'alternative_id': 'ALT2', 'statement': 'Reconstructed point targets and inferred roles, rather than player performance, drive observed errors.', 'linked_hypothesis_ids': ['H1', 'H2'], 'risk_types': ['measurement_bias'], 'discriminating_prediction_ids': ['P1', 'P2']},
        {'alternative_id': 'ALT3', 'statement': 'Small calibration cohorts and Monte Carlo error account for apparent calibration regressions.', 'linked_hypothesis_ids': ['H3'], 'risk_types': ['other'], 'discriminating_prediction_ids': ['P3']},
    ],
    'null_hypotheses': [
        {'null_id': 'N1', 'statement': 'Candidate and baseline conditional point MAE are equal on the locked future cohort.', 'linked_prediction_ids': ['P1'], 'rejection_or_compatibility_rule': 'Report paired match-cluster interval and predeclared metric; do not equate nonsignificance with equivalence.'},
        {'null_id': 'N2', 'statement': 'The PR228 wrapper and raw simulator have equal locked team-total MAE and delivery log loss on the fresh cohort.', 'linked_prediction_ids': ['P3'], 'rejection_or_compatibility_rule': 'No promotion unless the predeclared metrics do not materially regress.'},
    ],
    'negative_controls': [
        {'control_id': 'NC1', 'control_type': 'negative_outcome', 'rationale': 'An outcome computed before lock from future actual scores must not be available as a predictor.', 'expected_result': 'Any attempted future-observation feature causes an automatic chronology rejection.', 'failure_implication': 'Leakage or a pipeline integrity defect; stop evaluation and deployment.', 'linked_prediction_ids': ['P1', 'P4']},
    ],
    'operationalizations': [
        {'measurement_id': 'M-POINTS', 'construct': 'Conditional reconstructed fantasy points', 'variable': 'points_if_nonbowler and points_if_bowler', 'role': 'outcome', 'operational_definition': 'Existing official scoring function applied to source replay statistics under non-bowler/bowler conditional roles.', 'instrument_or_method': 'Immutable V2 artifact and replay implementation', 'unit': 'reconstructed points', 'timing': 'Completed match actual; only pre-cutoff features for prediction', 'population_or_system': 'Eligible future player-match rows', 'validity_evidence_source_ids': ['SRC-V2'], 'reliability_plan': 'Recompute scoring independently and preserve source fingerprints.', 'missingness_plan': 'Exclude only under explicit replay and identity rules; report exclusions.', 'blinding_or_masking': 'Freeze artifact before holdout evaluation.', 'threshold_rationale': 'MAE/RMSE on both conditional targets; not platform actual points.'},
        {'measurement_id': 'M-FIELDING', 'construct': 'Reconstructed fielding contribution', 'variable': 'actual_fielding_points', 'role': 'outcome', 'operational_definition': 'Scoring breakdown from catches, stumpings and run-out attribution.', 'instrument_or_method': 'Complete event replay', 'unit': 'reconstructed points', 'timing': 'Completed match', 'population_or_system': 'Eligible players', 'validity_evidence_source_ids': ['SRC-V2'], 'reliability_plan': 'Audit directness and participant coverage separately.', 'missingness_plan': 'Do not convert missing directness or fielders to observed zero.', 'blinding_or_masking': 'Predeclare role and dismissal strata before inspecting results.', 'threshold_rationale': 'Residual bias and MAE by documented event/role stratum.'},
        {'measurement_id': 'M-SIMULATOR', 'construct': 'Simulator delivery and match outcomes', 'variable': 'team totals, wickets and delivery outcomes', 'role': 'outcome', 'operational_definition': 'Paired trajectory predictions compared with completed source outcomes.', 'instrument_or_method': 'Exact seeded simulator with fixed priors and legal ledger', 'unit': 'runs, wickets and delivery outcomes', 'timing': 'Prediction before target outcome read', 'population_or_system': 'Eligible simulator fixtures', 'validity_evidence_source_ids': ['SRC-CALIBRATION'], 'reliability_plan': 'Require exact raw-trajectory reproduction before paired comparison.', 'missingness_plan': 'Preserve match exclusions and all 40 trajectories per match.', 'blinding_or_masking': 'No calibration on test results.', 'threshold_rationale': 'Predeclared MAE/RMSE/log loss/Brier/coverage/interval score.'},
        {'measurement_id': 'M-IDENTITY', 'construct': 'Starting-XI and forecast identity', 'variable': 'match/player IDs and timestamps', 'role': 'other', 'operational_definition': 'Distinct official identities with explicit replacement chains and pre-lock forecast timestamp.', 'instrument_or_method': 'Source registry, replacement reconstruction and immutable forecast record', 'unit': 'identifier and UTC timestamp', 'timing': 'Pre-lock forecast, completed result, future training cutoff', 'population_or_system': 'Eligible matches and player-match rows', 'validity_evidence_source_ids': ['SRC-V2', 'SRC-CONTEST'], 'reliability_plan': 'Reject duplicate IDs, late forecasts and unresolved replacements.', 'missingness_plan': 'Do not train from observations lacking a matching frozen forecast.', 'blinding_or_masking': 'No future substitute in prediction pool.', 'threshold_rationale': 'Exactly 22 distinct starter rows per eligible match.'},
        {'measurement_id': 'M-TIME', 'construct': 'Chronological availability boundary', 'variable': 'match_date, created date, forecast recorded_at, lock and result timestamps', 'role': 'other', 'operational_definition': 'Features fitted only on evidence available before prediction date.', 'instrument_or_method': 'UTC date/timestamp assertions', 'unit': 'ISO date/time', 'timing': 'Train before calibration before test; future confirmation strictly after 2026-12-19', 'population_or_system': 'All experiment records', 'validity_evidence_source_ids': ['SRC-V2', 'SRC-CALIBRATION'], 'reliability_plan': 'Audit no same-day history and locked split identity.', 'missingness_plan': 'Unknown timestamps block eligibility.', 'blinding_or_masking': 'Holdout not used for method selection.', 'threshold_rationale': 'New cohort only for confirmation.'},
    ],
    'analysis_plan': {
        'analyses': [
            {'analysis_id': 'A1', 'prediction_ids': ['P1'], 'estimand_ids': [], 'analysis_population': 'Future eligible T20 player-match observations after 2026-12-19', 'method': 'Exact frozen V2 artifact versus empirical baseline, with paired match-cluster bootstrap', 'effect_or_summary_measure': 'Conditional point MAE/RMSE and paired delta', 'uncertainty_method': 'Match-cluster bootstrap 95% interval', 'missing_data_plan': 'Explicit replay exclusions only; no imputation of future participant outcomes', 'multiplicity_plan': 'Predeclare primary targets; all secondary cohorts exploratory', 'sensitivity_analyses': ['By league and competition only under a frozen subgroup plan'], 'decision_rule': 'Do not promote on material regression; no guaranteed future accuracy', 'exploratory_or_confirmatory': 'confirmatory'},
            {'analysis_id': 'A2', 'prediction_ids': ['P2'], 'estimand_ids': [], 'analysis_population': 'Eligible replay events and fielding records', 'method': 'Descriptive fielding residual stratification with uncertainty', 'effect_or_summary_measure': 'Bias/MAE by dismissal and attribution strata', 'uncertainty_method': 'Match-cluster intervals; no causal claim', 'missing_data_plan': 'Missing attribution is missing, not zero', 'multiplicity_plan': 'Report all planned strata without automatic selection', 'sensitivity_analyses': ['Compare verified versus incomplete fielding metadata'], 'decision_rule': 'Candidate explanation remains until independently replicated', 'exploratory_or_confirmatory': 'confirmatory'},
            {'analysis_id': 'A3', 'prediction_ids': ['P3'], 'estimand_ids': [], 'analysis_population': 'Fresh eligible simulator matches after 2026-12-19', 'method': 'Paired seeded raw versus forward-calibrated simulator and empirical baselines', 'effect_or_summary_measure': 'MAE/RMSE/log loss/Brier/interval score differences', 'uncertainty_method': 'Paired match-cluster intervals and Monte Carlo diagnostics', 'missing_data_plan': 'All exclusions preserved; no generated leaderboard substitute', 'multiplicity_plan': 'Predeclare primary team-total metrics; other metrics secondary', 'sensitivity_analyses': ['By season, format, venue and innings'], 'decision_rule': 'Do not promote any material regression', 'exploratory_or_confirmatory': 'confirmatory'},
            {'analysis_id': 'A4', 'prediction_ids': ['P4'], 'estimand_ids': [], 'analysis_population': 'Source-listed participant records with explicit replacements', 'method': 'Independent identity/replacement audit', 'effect_or_summary_measure': 'Exact starter counts and replacement exclusion violations', 'uncertainty_method': 'Deterministic source reconciliation', 'missing_data_plan': 'Explicit unverified participant exclusion', 'multiplicity_plan': 'Integrity gate, not a scoring comparison', 'sensitivity_analyses': ['By IPL and ILT20 seasons'], 'decision_rule': 'Any leakage fails the match and blocks training', 'exploratory_or_confirmatory': 'confirmatory'},
        ],
        'harking_control': 'All currently observed results are exploratory. Freeze a future-cohort evaluation plan before inspecting new target outcomes; do not relabel these data-derived hypotheses as a priori.',
        'deviation_reporting': 'Log model changes, excluded records, metric changes and every analysis deviation with date, owner and result-awareness.',
    },
    'evidence': {'ledger_path': 'evidence-ledger.csv', 'source_ids': ['SRC-V2', 'SRC-CALIBRATION', 'SRC-CONTEST'], 'search_boundary_id': 'SEARCH-DISHA-20261221', 'evidence_limitations': ['No independent platform identity, actual contest leaderboard or genuine untouched post-cutoff cohort currently exists.']},
    'risk_register': {'confounding': ['Competition, season, venue and role mix can jointly affect model choice and errors.'], 'selection_bias': ['Replay eligibility and unrecorded participants may change cohort composition.'], 'collider_bias': ['Conditioning on post-match complete evidence can induce selection bias.'], 'reverse_causation': ['Actual points cannot be used to explain a forecast already frozen.'], 'measurement_bias': ['Inferred roles, replay directness and reconstructed platform points can distort residuals.'], 'other': ['Small samples and Monte Carlo error can masquerade as drift.']},
    'ethics_and_feasibility': {'human_subjects_gate': 'not_applicable', 'animal_research_gate': 'not_applicable', 'biosafety_gate': 'not_applicable', 'dual_use_gate': 'not_applicable', 'regulatory_gate': 'not_applicable', 'data_governance_gate': 'approved', 'feasibility_status': 'feasible_for_planning', 'required_reviews': ['Accountable domain/model review before any production activation'], 'unresolved_blocks': ['Future untouched cohort', 'Actual contest identity and complete result evidence', 'Platform-verified scoring and roles']},
    'ai_use': {'used': False, 'sensitive_or_unpublished_data_sent_externally': False, 'local_policy_checked': True, 'citation_verification_required': True, 'human_accountable': True, 'diversity_mitigation': 'Retain rival explanations, negative controls and human review; no automatic candidate selection.'},
}
(OUT / 'hypothesis-record.json').write_text(json.dumps(record, indent=2) + '\n')

with (OUT / 'prediction-rival-matrix.csv').open('w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=['prediction_id','hypothesis_id','rival_hypothesis_ids','conditions','observable','expected_if_focal','expected_if_rivals','falsifier','indeterminate_result','boundary_conditions','measurement_ids','negative_control_ids','analysis_ids','uncertainty'])
    writer.writeheader()
    for p in record['predictions']:
        writer.writerow({'prediction_id': p['prediction_id'], 'hypothesis_id': p['hypothesis_id'], 'rival_hypothesis_ids': ';'.join(p['rival_hypothesis_ids']), 'conditions': p['conditions'], 'observable': p['observable'], 'expected_if_focal': p['expected_pattern'], 'expected_if_rivals': 'Selection, measurement, temporal drift or random variation can produce alternative patterns.', 'falsifier': p['falsifier'], 'indeterminate_result': 'Evidence is missing, identity/chronology fails, or uncertainty prevents discrimination.', 'boundary_conditions': 'Only eligible future matches; no real contest rank inference.', 'measurement_ids': ';'.join(p['measurement_ids']), 'negative_control_ids': 'NC1', 'analysis_ids': ';'.join(p['analysis_ids']), 'uncertainty': 'Match-cluster uncertainty and source eligibility limitations'})

controls = {'schema_version': '2.0', 'checklist_id': 'FC-DISHA-20261221', 'record_id': record['project_id'], 'hypotheses': []}
for h in record['hypotheses']:
    p = next(p for p in record['predictions'] if p['hypothesis_id'] == h['hypothesis_id'])
    controls['hypotheses'].append({'hypothesis_id': h['hypothesis_id'], 'candidate_status': 'candidate', 'assumptions': h['assumptions'], 'boundary_conditions': h['boundary_conditions'], 'falsifier': {'prediction_id': p['prediction_id'], 'conditions': p['conditions'], 'observable': p['observable'], 'incompatible_result': p['falsifier'], 'assumption_failure_checks': ['Verify source identity, chronology, eligibility and measurement before interpretation.']}, 'discriminating_tests': [{'test_id': 'DT-' + p['prediction_id'] + '-' + rival, 'rival_hypothesis_id': rival, 'focal_expected': p['expected_pattern'], 'rival_expected': 'Retrospective selection, measurement errors, drift or random variation explains the outcome.', 'indeterminate_result': 'Controls fail or evidence cannot distinguish candidates.'} for rival in p['rival_hypothesis_ids']], 'nulls': [{'null_id': 'N-' + p['prediction_id'], 'statement': 'The candidate and its comparator produce no distinguishable outcome difference under the locked protocol.', 'analysis_id': p['analysis_ids'][0], 'interpretation_limit': 'Failure to reject does not establish equivalence or validate another candidate.'}], 'controls': [{'control_id': 'NC1', 'control_type': 'negative_outcome', 'rationale': 'Future actuals cannot be a legitimate pre-match feature.', 'expected_result': 'Chronology rejects future evidence.', 'failure_implication': 'Stop training and deployment for integrity repair.'}], 'outcome_interpretation': {'consistent_with_candidate': 'Expected pattern is observed on the untouched cohort with controls passing.', 'challenges_candidate': 'Predeclared incompatible result with credible measurements.', 'supports_neither_or_mixed': 'Missing evidence, controls fail or uncertainty prevents discrimination.'}, 'human_review_status': 'pending'})
(OUT / 'falsification-controls.json').write_text(json.dumps(controls, indent=2) + '\n')

checklist = {'schema_version': '2.0', 'checklist_id': 'OP-DISHA-20261221', 'record_id': record['project_id'], 'human_reviewer': 'Qualified cricket/model measurement reviewer pending', 'items': []}
for m in record['operationalizations']:
    checklist['items'].append({'measurement_id': m['measurement_id'], 'applicability': 'applicable', 'construct_defined': True, 'variable_role': m['role'], 'operational_definition_recorded': True, 'population_scope_recorded': True, 'unit_or_categories_recorded': True, 'timing_recorded': True, 'instrument_or_method_recorded': True, 'validity_evidence_source_ids': m['validity_evidence_source_ids'], 'validity_applicability_reviewed': False, 'reliability_or_repeatability_plan_recorded': True, 'calibration_or_quality_control_status': 'planned', 'measurement_invariance_or_comparability_status': 'unresolved', 'masking_status': 'planned', 'missingness_plan_recorded': True, 'threshold_or_cutpoint_status': 'planned', 'limitations_recorded': True, 'human_review_status': 'pending', 'note': 'Reconstructed research target, not verified platform-awarded points or actual contest result.'})
(OUT / 'operationalization.json').write_text(json.dumps(checklist, indent=2) + '\n')

ledger = [
    {'source_id': 'SRC-V2', 'claim_ids': 'H1;H2;H4;P1;P2;P4', 'title': 'Replacement-aware V2 candidate, features and independent metrics', 'authors_or_organization': 'DISHA research runtime', 'publication_date': '2026-12-21', 'source_type': 'dataset_or_registry', 'identifier': 'S3:20261221-starting-xi', 'url': 'https://github.com/Tashima-Tarsh/DISHA-1.1', 'accessed_on': '2026-12-21', 'relation': 'mixed', 'study_design_or_document_type': 'Chronological historical model evaluation artifact', 'limitations': 'Reconstructed points, not actual platform points or untouched confirmation', 'notes': 'Exact S3 URI is retained in the hypothesis evidence artifact.'},
    {'source_id': 'SRC-CALIBRATION', 'claim_ids': 'H3;P3', 'title': 'Paired raw versus legal-moment simulator/delivery evaluation', 'authors_or_organization': 'DISHA research runtime', 'publication_date': '2026-12-21', 'source_type': 'dataset_or_registry', 'identifier': 'S3:t20-delivery-calibration:20261221-v1', 'url': 'https://github.com/Tashima-Tarsh/DISHA-1.1', 'accessed_on': '2026-12-21', 'relation': 'challenging', 'study_design_or_document_type': 'Paired seeded chronological simulator experiment', 'limitations': 'Small simulator cohort and reconstructed proxy outcomes', 'notes': 'Exact S3 URI is retained in the hypothesis evidence artifact.'},
    {'source_id': 'SRC-CONTEST', 'claim_ids': 'P1;P4', 'title': 'STA-HEA arithmetic and contest-rank evidence gap', 'authors_or_organization': 'DISHA research runtime', 'publication_date': '2026-12-21', 'source_type': 'other', 'identifier': 'S3:contest-rank-evidence-gap:v1', 'url': 'https://github.com/Tashima-Tarsh/DISHA-1.1', 'accessed_on': '2026-12-21', 'relation': 'safety', 'study_design_or_document_type': 'Contest evidence sufficiency audit', 'limitations': 'Missing contest identity, complete leaderboard and authoritative timestamps', 'notes': 'No simulated leaderboard is substituted for an actual contest.'},
]
with (OUT / 'evidence-ledger.csv').open('w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=list(ledger[0]))
    writer.writeheader(); writer.writerows(ledger)

boundary = {'schema_version': '2.0', 'search_boundary_id': 'SEARCH-DISHA-20261221', 'searched_on': '2026-12-21', 'searched_by': 'DISHA authorized research runtime', 'purpose': 'Document the bounded evidence used for rival candidate construction.', 'databases_or_indexes': ['Canonical DISHA S3 evidence and paired experiment outputs', 'K-Dense Scientific Agent Skills source tree at e4e38c16181e688f379e7fbe287a9fae882b447d'], 'queries': ['V2 conditional-point metrics and feature provenance', 'paired legal-moment calibration and delivery metrics', 'actual contest identity and frozen pre-lock forecast evidence'], 'date_limits': 'Canonical evidence inspected through 2026-12-19; plan authored 2026-12-21.', 'language_limits': 'English source and metadata records.', 'inclusion_scope': 'Immutable artifact provenance and reproducible chronological evaluation.', 'exclusion_scope': 'Simulated leaderboards, hardcoded historical winners and post-lock observations as predictors.', 'known_limitations': ['No actual contest identity, full leaderboard or future untouched cohort'], 'last_result_screened_or_stop_rule': 'All listed canonical experiment artifacts were inspected; no comprehensive literature or novelty search was performed.', 'novelty_status': 'not_assessed'}
(OUT / 'search-boundary.json').write_text(json.dumps(boundary, indent=2) + '\n')

commands = [
    ('schema', ['validate_hypothesis_schema.py', str(OUT / 'hypothesis-record.json')]),
    ('matrix', ['validate_prediction_matrix.py', str(OUT / 'prediction-rival-matrix.csv')]),
    ('controls', ['check_falsification_controls.py', str(OUT / 'falsification-controls.json')]),
    ('operationalization', ['check_operationalization.py', str(OUT / 'operationalization.json')]),
    ('ledger', ['audit_evidence_ledger.py', str(OUT / 'evidence-ledger.csv'), str(OUT / 'search-boundary.json')]),
]
for name, args in commands:
    result = subprocess.run(['python', str(K / args[0]), *args[1:]], capture_output=True, text=True)
    (OUT / (name + '-validation.json')).write_text(result.stdout + result.stderr)
    print(name, 'exit', result.returncode, result.stdout[:1000], result.stderr[:1000])
    if result.returncode:
        raise SystemExit(result.returncode)
print('HYPOTHESIS_PLAN_VALIDATED')
