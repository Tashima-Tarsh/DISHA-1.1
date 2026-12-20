import pytest

from gl_engine.intelligence.scientific_status import capability_status, winner_gate


def manifest(count=80):
    return {"schema_version": "disha.scientific-partition.v1",
            "training_match_ids": ["train"],
            "calibration_match_ids": ["cal"],
            "selection_match_ids": ["selection"],
            "confirmation_match_ids": [f"future-{i}" for i in range(count)],
            "confirmation_used_for_selection": False,
            "confirmation_opened": False,
            "availability_verified": True}


def confirmation(count=80):
    return {"matches": count, "raw": {"log_loss": 1.65, "brier": .75},
            "selected": {"log_loss": 1.62, "brier": .74},
            "uncertainty_vs_raw": {"log_loss_difference_ci95": [-.1, -.01],
                                   "brier_difference_ci95": [-.1, -.01]}}


def test_partition_manifest_is_mandatory_and_count_must_match():
    with pytest.raises(ValueError, match="manifest"):
        winner_gate(confirmation(), untouched=True)
    with pytest.raises(ValueError, match="count"):
        winner_gate(confirmation(42), untouched=True, partition_manifest=manifest())


def test_selection_overlap_and_already_opened_confirmation_fail_closed():
    bad = manifest()
    bad["selection_match_ids"] = ["future-0"]
    with pytest.raises(ValueError, match="overlaps"):
        winner_gate(confirmation(), untouched=True, partition_manifest=bad)
    bad = manifest()
    bad["confirmation_opened"] = True
    with pytest.raises(ValueError, match="opened"):
        winner_gate(confirmation(), untouched=True, partition_manifest=bad)


def test_winner_gate_preserves_paired_metric_requirements():
    result = winner_gate(confirmation(), untouched=True, partition_manifest=manifest())
    assert result["winner_go"] is True
    assert result["scientific_certification_required_for_matchday"] is False
    failed = confirmation()
    failed["uncertainty_vs_raw"]["brier_difference_ci95"][1] = .01
    assert winner_gate(failed, untouched=True, partition_manifest=manifest())["status"] == "FAILED_VALIDATION"


def test_promotion_requires_scientific_and_explicit_approval():
    assert capability_status(executed=False) == "NOT_EXECUTED"
    assert capability_status(executed=True, eligible_matches=80, confirmation_untouched=False) == "INSUFFICIENT_EVIDENCE"
    assert capability_status(executed=True, eligible_matches=80, confirmation_untouched=True) == "FAILED_VALIDATION"
    assert capability_status(executed=True, eligible_matches=80, confirmation_untouched=True,
                             metrics_pass=True, full_match_pass=True, fantasy_pass=True) == "RESEARCH_VALIDATED"
    assert capability_status(executed=True, eligible_matches=80, confirmation_untouched=True,
                             metrics_pass=True, full_match_pass=True, fantasy_pass=True,
                             approved=True, deployed_revision="abc") == "PRODUCTION_PROMOTED"


@pytest.mark.parametrize("count", [2, 12, 42, 79, 80, 160])
def test_no_fixed_bbl_quota_when_paired_evidence_passes(count):
    result = winner_gate(confirmation(count), untouched=True, partition_manifest=manifest(count))
    assert result["winner_go"] is True
    assert result["fixed_match_quota"] is None
    assert result["additional_matches_required"] is None


def test_no_evidence_or_invalid_uncertainty_remains_unqualified():
    assert capability_status(executed=True, eligible_matches=0, confirmation_untouched=True,
                             metrics_pass=True, full_match_pass=True, fantasy_pass=True) == "INSUFFICIENT_EVIDENCE"
    assert winner_gate(confirmation(1), untouched=True, partition_manifest=manifest(1))["winner_go"] is False
    bad = confirmation(12)
    bad["uncertainty_vs_raw"]["brier_difference_ci95"] = [float("nan"), -.01]
    assert winner_gate(bad, untouched=True, partition_manifest=manifest(12))["status"] == "INSUFFICIENT_EVIDENCE"


def test_capability_uses_evidence_not_global_quota():
    flags = dict(executed=True, eligible_matches=12, confirmation_untouched=True,
                 metrics_pass=True, full_match_pass=True, fantasy_pass=True)
    assert capability_status(**flags) == "RESEARCH_VALIDATED"
    assert capability_status(**flags, required_matches=20) == "INSUFFICIENT_EVIDENCE"
