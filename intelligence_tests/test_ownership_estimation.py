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
    assert result[0]["ownership_estimation_status"] == "OBSERVED_CALLER_SUPPLIED"


def test_trained_candidate_requires_forward_evidence_and_never_name_only_prediction():
    model = OwnershipLeverageModel()
    with pytest.raises(ValueError, match="forward-evaluated ownership candidate"):
        model.activate_trained_candidate({"status":"TRAINED_UNVERIFIED"})


def test_evaluated_candidate_can_supply_bounded_uncertainty():
    candidate = {
        "status":"FORWARD_EVALUATED_CANDIDATE",
        "method":"catboost",
        "weights":{"projection":0.5,"price":0.2,"recency":0.3,"fame":0.0},
        "residual_std":8.0,
        "holdout_matches":40,
        "baseline_mae":12.0,
        "candidate_mae":10.0,
        "model_sha256":"a"*64,
    }
    model = OwnershipLeverageModel()
    model.activate_trained_candidate(candidate)
    rows = model.predict_ownership(players())
    assert rows[0]["ownership_estimation_status"] == "FORWARD_EVALUATED_CANDIDATE"
    assert rows[0]["ownership_uncertainty"] >= 8.0
    assert model.estimation_metadata()["method"] == "catboost"
