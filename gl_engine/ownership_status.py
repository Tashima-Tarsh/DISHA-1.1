"""Public status of the built-in ownership estimator; no model certification."""


def ownership_estimation_status():
    return {
        "status": "HEURISTIC_UNCALIBRATED_NOT_ML_MODEL",
        "ownership_source": "RULE_BASED_PRIOR",
        "generated_field_hero11": {"method": "CONDITIONAL_CVC_FROM_PICK_SHARE",
            "training_matches": 17, "available_from": "2026-12-29",
            "activation": "contest_simulation.hero11_match_date",
            "selection_model": "HISTORICAL_PLAYER_SHRINKAGE_WITH_UNKNOWN_PLAYER_FALLBACK",
            "field_fit": "LEGAL_XI_RAKING_AND_ORDERED_CVC_BALANCING",
            "duplicate_tiebreak": "hero11-duplication-v2",
            "duplication": "RIDGE_DIAGNOSTIC", "rank_calibrated": False},
        "method": "softmax heuristic; no learned ownership calibration",
        "actual_ownership_calibrated": False,
        "calibration_training_path": "IMPLEMENTED_NOT_ACTIVATED",
        "calibration_algorithm": "chronological ridge-affine candidate with held-out baseline comparison",
        "calibration_minimum_matches": 12,
        "calibration_minimum_players_per_match": 12,
        "calibration_required_evidence": "Source-bound frozen pre-lock priors and observed ownership from distinct match groups; independent source verification before promotion.",
    }
