"""Public status of the built-in ownership estimator; no model certification."""


def ownership_estimation_status():
    return {
        "status": "HEURISTIC_UNCALIBRATED_NOT_ML_MODEL",
        "ownership_source": "RULE_BASED_PRIOR",
        "method": "softmax heuristic; no learned ownership calibration",
        "actual_ownership_calibrated": False,
        "calibration_training_path": "IMPLEMENTED_NOT_ACTIVATED",
        "calibration_algorithm": "chronological ridge-affine candidate with held-out baseline comparison",
        "calibration_minimum_matches": 12,
        "calibration_minimum_players_per_match": 12,
        "calibration_required_evidence": "Source-bound frozen pre-lock priors and observed ownership from distinct match groups; independent source verification before promotion.",
    }
