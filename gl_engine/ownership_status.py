"""Describe exactly which ownership estimators are available and their evidence."""
from .intelligence.hero11_predictions import artifact
from .intelligence.generated_contest import field_duplication_artifact


def ownership_estimation_status():
    history=artifact("hero11_history_v2")
    field=field_duplication_artifact()
    from .intelligence.opponent_rank_calibration import summary
    rank_summary=summary()
    return {
        "status": "HERO11_HISTORICAL_OWNERSHIP_MODEL_ACTIVE" if history["eligible"] else "HEURISTIC_UNCALIBRATED_NOT_ML_MODEL",
        "ownership_source": "HISTORICAL_HERO11_PLAYER_SHRINKAGE_FOR_EXPLICIT_MISSING_MARGINALS",
        "generated_field_hero11": {"method": "CONDITIONAL_CVC_FROM_PICK_SHARE",
            "training_matches": history["matches"], "available_from": "2026-12-30",
            "activation": "contest_simulation.hero11_match_date; explicit allow_missing_ownership for estimates",
            "selection_model": history["schema"],"historical_holdout":history["validation"],
            "historical_holdout_matches":history["holdout_matches"],"historical_holdout_scope":history["holdout_scope"],
            "field_fit": "LEGAL_XI_RAKING_AND_ORDERED_CVC_BALANCING",
            "duplicate_tiebreak": "hero11-duplication-v3-fit-21contests",
            "rank_tiebreak":"v3_marginal_7feat_refit_21contests",
            "duplication": field["schema"],"duplicate_target_heldout":field["heldout"], "rank_calibrated": False},
        "method": "Historical player shrinkage, selected by older contest holdouts and audited on later observed pools; general non-Hero11 heuristic unchanged",
        "historical_model_active": history["eligible"],
        "full_opponent_rank_calibration": rank_summary,
        "actual_ownership_calibrated": False,
        "calibration_training_path": "FROZEN_PRELOCK_AFFINE_REQUIRES_INDEPENDENT_EVIDENCE",
        "calibration_algorithm": "chronological ridge-affine candidate with held-out baseline comparison",
        "calibration_minimum_matches": 12,
        "calibration_minimum_players_per_match": 12,
        "calibration_required_evidence": "Source-bound frozen pre-lock priors and observed ownership from distinct match groups; independent source verification before prospective calibration.",
    }
