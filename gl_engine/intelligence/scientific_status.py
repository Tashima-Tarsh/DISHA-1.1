"""Truthful per-capability scientific status, without inferred promotion."""
STATUSES = {"NOT_EXECUTED", "INSUFFICIENT_EVIDENCE", "FAILED_VALIDATION",
            "RESEARCH_VALIDATED", "SCIENTIFICALLY_QUALIFIED", "PRODUCTION_PROMOTED"}


def capability_status(*, executed=False, eligible_matches=0, required_matches=80,
                      confirmation_untouched=False, metrics_pass=False,
                      full_match_pass=False, fantasy_pass=False,
                      approved=False, deployed_revision=None):
    for name, value in {"eligible_matches": eligible_matches, "required_matches": required_matches}.items():
        if type(value) is not int or value < 0:
            raise ValueError(name + " must be a nonnegative integer")
    if not executed:
        return "NOT_EXECUTED"
    if eligible_matches < required_matches or not confirmation_untouched:
        return "INSUFFICIENT_EVIDENCE"
    if not (metrics_pass and full_match_pass and fantasy_pass):
        return "FAILED_VALIDATION"
    if not approved:
        return "RESEARCH_VALIDATED"
    if deployed_revision is None:
        return "SCIENTIFICALLY_QUALIFIED"
    return "PRODUCTION_PROMOTED"


def winner_gate(confirmation, *, untouched=False, partition_manifest=None):
    """Apply the frozen winner gate using a verified partition manifest."""
    if not isinstance(confirmation, dict):
        raise ValueError("Confirmation report required")
    required_matches = 80
    if partition_manifest is None:
        raise ValueError("Provenance-bound partition manifest required")
    if partition_manifest.get("schema_version") != "disha.scientific-partition.v1":
        raise ValueError("Unsupported partition manifest")
    for field in ("training_match_ids", "calibration_match_ids", "selection_match_ids", "confirmation_match_ids"):
        values = partition_manifest.get(field)
        if not isinstance(values, list) or not values or any(not isinstance(value, str) or not value for value in values):
            raise ValueError("Nonempty match identity partition required: " + field)
        if len(set(values)) != len(values):
            raise ValueError("Duplicate match identity in " + field)
    training = set(partition_manifest["training_match_ids"])
    calibration = set(partition_manifest["calibration_match_ids"])
    selection = set(partition_manifest["selection_match_ids"])
    confirmation_ids = set(partition_manifest["confirmation_match_ids"])
    if (training | calibration | selection) & confirmation_ids:
        raise ValueError("Confirmation overlaps training/calibration/selection")
    if partition_manifest.get("confirmation_used_for_selection") is not False:
        raise ValueError("Confirmation has been used for selection")
    if partition_manifest.get("confirmation_opened") is not False:
        raise ValueError("Confirmation was already opened before protocol freeze")
    if partition_manifest.get("availability_verified") is not True:
        raise ValueError("Point-in-time availability is not verified")
    count = confirmation.get("matches", 0)
    if count != len(confirmation_ids):
        raise ValueError("Confirmation count does not match partition identities")
    untouched = untouched and partition_manifest.get("confirmation_used_for_selection") is False
    if not untouched or count < required_matches:
        return {"status": "INSUFFICIENT_EVIDENCE", "winner_go": False,
                "additional_matches_required": max(0, required_matches - count),
                "confirmation_used_for_selection": not untouched}
    raw, selected = confirmation["raw"], confirmation["selected"]
    uncertainty = confirmation["uncertainty_vs_raw"]
    passed = (selected["log_loss"] < raw["log_loss"] and selected["brier"] < raw["brier"]
              and uncertainty["log_loss_difference_ci95"][1] < 0
              and uncertainty["brier_difference_ci95"][1] < 0)
    return {"status": "RESEARCH_VALIDATED" if passed else "FAILED_VALIDATION",
            "winner_go": passed, "additional_matches_required": 0,
            "confirmation_used_for_selection": False}
