"""Public status of the built-in ownership estimator; no model certification."""


def ownership_estimation_status():
    return {
        "status": "HEURISTIC_UNCALIBRATED_NOT_ML_MODEL",
        "ownership_source": "RULE_BASED_PRIOR",
        "method": "softmax heuristic; no learned ownership calibration",
        "actual_ownership_calibrated": False,
    }
