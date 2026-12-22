"""Ownership estimation separates observations, heuristics and trained candidates."""
import numpy as np
import pytest

from gl_engine.ownership_leverage_model import OwnershipLeverageModel


def players():
    return [
        {"id":"a","name":"Alpha","role":"BAT","credits":8.0,"projected_points":60.0,"last_match_pts":55.0},
        {"id":"b","name":"Beta","role":"BOWL","credits":9.0,"projected_points":45.0,"last_match_pts":20.0},
    ]


def test_legacy_estimator_is_labeled_heuristic_not_calibrated():
    model = OwnershipLeverageModel()
    rows = model.predict_ownership(players())
    assert model.estimation_metadata()["status"] == "HEURISTIC_UNCALIBRATED_NOT_ML_MODEL"
    assert model.estimation_metadata()["ownership_source"] == "RULE_BASED_PRIOR"
    assert rows[0]["ownership_estimation_status"] == "HEURISTIC_UNCALIBRATED_NOT_ML_MODEL"


def test_observed_ownership_is_preserved_not_replaced_by_model():
    model = OwnershipLeverageModel()
    row = players()[0]
    row["ownership"] = 17.25
    result = model.predict_ownership([row])
    assert result[0]["projected_ownership"] == 17.25
    assert result[0]["ownership_estimation_status"] == "CALLER_SUPPLIED_UNVERIFIED"


def test_candidate_cannot_be_activated_from_metrics_without_verified_model_artifact():
    model = OwnershipLeverageModel()
    with pytest.raises(NotImplementedError, match="verified model artifact"):
        model.activate_trained_candidate({"status":"FORWARD_EVALUATED_CANDIDATE", "method":"catboost"})


def test_canonical_projected_ownership_is_preserved():
    model = OwnershipLeverageModel()
    row = {**players()[0], "projected_ownership":17.25, "ownership_available":True}
    result = model.predict_ownership([row])
    assert result[0]["projected_ownership"] == 17.25
    assert result[0]["ownership_estimation_status"] == "CALLER_SUPPLIED_UNVERIFIED"


def test_canonical_supplied_ownership_wins_over_legacy_key():
    row = {**players()[0], "projected_ownership":17.25, "ownership_available":True, "ownership":70.0}
    assert OwnershipLeverageModel().predict_ownership([row])[0]["projected_ownership"] == 17.25


def test_supplied_ownership_must_be_complete_and_valid():
    with pytest.raises(ValueError, match="complete, finite"):
        OwnershipLeverageModel().predict_ownership([{**players()[0], "ownership":17.25}, players()[1]])
    with pytest.raises(ValueError, match="complete, finite"):
        OwnershipLeverageModel().predict_ownership([{**players()[0], "ownership":101}])
