import pytest

from gl_engine.intelligence.scientific_status import capability_status, winner_gate


def test_untouched_confirmation_and_minimum_matches_are_mandatory():
    result = winner_gate({"matches": 80}, untouched=False)
    assert result["status"] == "INSUFFICIENT_EVIDENCE" and not result["winner_go"]
    result = winner_gate({"matches": 42}, untouched=True)
    assert result["additional_matches_required"] == 38


def test_winner_gate_does_not_weaken_metric_requirements():
    confirmation = {"matches": 80, "raw": {"log_loss": 1.65, "brier": .75},
                    "selected": {"log_loss": 1.62, "brier": .74},
                    "uncertainty_vs_raw": {"log_loss_difference_ci95": [-.1, -.01],
                                           "brier_difference_ci95": [-.1, -.01]}}
    assert winner_gate(confirmation, untouched=True)["winner_go"] is True
    confirmation["uncertainty_vs_raw"]["brier_difference_ci95"][1] = .01
    assert winner_gate(confirmation, untouched=True)["status"] == "FAILED_VALIDATION"


def test_promotion_requires_scientific_and_explicit_approval():
    assert capability_status(executed=False) == "NOT_EXECUTED"
    assert capability_status(executed=True, eligible_matches=80, confirmation_untouched=False) == "INSUFFICIENT_EVIDENCE"
    assert capability_status(executed=True, eligible_matches=80, confirmation_untouched=True) == "FAILED_VALIDATION"
    assert capability_status(executed=True, eligible_matches=80, confirmation_untouched=True,
                             metrics_pass=True, full_match_pass=True, fantasy_pass=True) == "RESEARCH_VALIDATED"
    assert capability_status(executed=True, eligible_matches=80, confirmation_untouched=True,
                             metrics_pass=True, full_match_pass=True, fantasy_pass=True,
                             approved=True, deployed_revision="abc") == "PRODUCTION_PROMOTED"
