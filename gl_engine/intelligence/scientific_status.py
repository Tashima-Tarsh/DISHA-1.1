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


def winner_gate(confirmation, *, required_matches=80, untouched=False):
    """Apply the frozen winner gate without changing its evidence requirements."""
    if not isinstance(confirmation, dict):
        raise ValueError("Confirmation report required")
    count = confirmation.get("matches", 0)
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
