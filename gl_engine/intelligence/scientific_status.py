"""Optional performance evidence diagnostics, never a Grand League execution prerequisite.

Legacy status and winner_go fields describe measured evidence only. An unsuccessful
or absent scientific evaluation must not block a legal operational lineup.
"""
import math

STATUSES = {"NOT_EXECUTED", "INSUFFICIENT_EVIDENCE", "FAILED_VALIDATION",
            "RESEARCH_VALIDATED", "SCIENTIFICALLY_QUALIFIED", "PRODUCTION_PROMOTED"}


def capability_status(*, executed=False, eligible_matches=0, required_matches=None,
                      confirmation_untouched=False, metrics_pass=False,
                      full_match_pass=False, fantasy_pass=False,
                      approved=False, deployed_revision=None):
    """Optional protocol-specific sample target; no global competition quota."""
    if type(eligible_matches) is not int or eligible_matches < 0:
        raise ValueError("eligible_matches must be a nonnegative integer")
    if required_matches is not None and (type(required_matches) is not int or required_matches < 0):
        raise ValueError("required_matches must be a nonnegative integer or None")
    if not executed:
        return "NOT_EXECUTED"
    if not eligible_matches or not confirmation_untouched or (required_matches is not None and eligible_matches < required_matches):
        return "INSUFFICIENT_EVIDENCE"
    if not (metrics_pass and full_match_pass and fantasy_pass):
        return "FAILED_VALIDATION"
    if not approved:
        return "RESEARCH_VALIDATED"
    if deployed_revision is None:
        return "SCIENTIFICALLY_QUALIFIED"
    return "PRODUCTION_PROMOTED"


def winner_gate(confirmation, *, untouched=False, partition_manifest=None):
    """Evaluate an optional frozen winner comparison, not an operational gate."""
    if not isinstance(confirmation, dict):
        raise ValueError("Confirmation report required")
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
    # At least two independent matches are needed to estimate between-match
    # uncertainty; this is a structural check, not a certification target.
    result = {"matches": count, "additional_matches_required": None,
              "fixed_match_quota": None, "confirmation_used_for_selection": not untouched,
              "scientific_certification_required_for_matchday": False}
    if not untouched or count < 2:
        return {**result, "status": "INSUFFICIENT_EVIDENCE", "winner_go": False}
    raw, selected = confirmation.get("raw", {}), confirmation.get("selected", {})
    uncertainty = confirmation.get("uncertainty_vs_raw", {})
    def finite(value):
        return type(value) in (int, float) and math.isfinite(value)
    for metric in ("log_loss", "brier"):
        ci = uncertainty.get(metric + "_difference_ci95")
        if (not finite(raw.get(metric)) or not finite(selected.get(metric))
                or not isinstance(ci, (list, tuple)) or len(ci) != 2
                or not all(finite(v) for v in ci) or ci[0] > ci[1]):
            return {**result, "status": "INSUFFICIENT_EVIDENCE", "winner_go": False}
    passed = (selected["log_loss"] < raw["log_loss"] and selected["brier"] < raw["brier"]
              and uncertainty["log_loss_difference_ci95"][1] < 0
              and uncertainty["brier_difference_ci95"][1] < 0)
    return {**result, "status": "RESEARCH_VALIDATED" if passed else "FAILED_VALIDATION",
            "winner_go": passed}
