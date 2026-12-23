"""Per-model fantasy evidence readiness; never substitutes missing evidence."""
from __future__ import annotations

from .evidence_ingestion import missing_fields
from .model_evidence_readiness import evaluate_observed_ownership, evaluate_rank_records
from .ownership_calibration import fit_ownership_candidate

TARGETS = (
    "fantasy_points_calibration", "ownership_calibration",
    "captain_ownership_calibration", "vice_captain_ownership_calibration",
    "contest_rank_calibration", "profitability_evaluation",
)


def readiness(document, *, ownership_rows=(), result_records=()):
    coverage = missing_fields(document)
    ownership = evaluate_observed_ownership(list(ownership_rows))
    ranks = evaluate_rank_records(list(result_records))
    blockers = {}
    for target in TARGETS:
        if not coverage["training_eligibility"].get(target, False):
            blockers[target] = ["Complete authorized timestamp-valid " + target.replace("_", " ") + " evidence required"]
    if target_available := coverage["training_eligibility"].get("ownership_calibration", False):
        if not ownership["trained_artifact_created"]:
            blockers["ownership_calibration"] = ownership["missing_evidence"]
    if not ranks["qualifying_records"]:
        blockers["contest_rank_calibration"] = ["Qualifying completed forecast/result lineage required"]
    return {
        "status": "READY_FOR_BOUNDED_EVALUATION" if not blockers else "EVIDENCE_BLOCKED",
        "evidence_coverage": coverage,
        "ownership_evaluation": ownership,
        "contest_evaluation": ranks,
        "blocked_models": blockers,
        "collection_required": {
            "captain_pct": "Optional when unavailable: authorized pre-lock captain selection percentages",
            "vice_captain_pct": "Optional when unavailable: authorized pre-lock vice-captain selection percentages",
            "opponent_compositions": "Not required for cricket prediction or synthetic fields; collect authorized post-lock compositions where available",
            "leaderboard": "Complete authorized final leaderboard with exact entry count for observed validation only",
            "prize_distribution": "Contest entry fee, payout and tie rules for observed profitability only",
            "historical_results": "Frozen pre-lock forecasts linked to final outcomes for observed validation only",
        },
        "synthetic_field_policy": {
            "available_without_opponent_compositions": True,
            "missing_cvc_are_neutral_priors_not_zero_observations": True,
            "output_class": "SYNTHETIC_NOT_OBSERVED_CONTEST_EVIDENCE",
            "observed_validation_separate": True,
        },
        "cricket_prediction_pipeline_blocked": False,
        "production_eligible": False,
        "guaranteed_rank_one": False,
    }
