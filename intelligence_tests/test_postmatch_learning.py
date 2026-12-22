import copy
import json

import pytest

from gl_engine.intelligence.postmatch_learning import (
    build_learning_record,
    fit_residual_calibration,
    training_observations,
)


def fixture():
    players = [
        {"player_id": str(i), "platform_role": "AR", "post_match_unmultiplied_points": i,
         "pre_match_displayed_points": 999}
        for i in range(12)
    ]
    return {
        "players": players,
        "lineups": [
            {"id": "a", "players": [str(i) for i in range(11)], "c": "0", "vc": "1", "displayed": 55.5},
            {"id": "b", "players": [str(i) for i in range(1, 12)], "c": "11", "vc": "10", "displayed": 82},
        ],
        "match_id": "example",
        "contest_lock_at": "2026-01-01T10:00:00Z",
        "result_at": "2026-01-01T15:00:00Z",
        "source": "synthetic test",
    }


def forecast():
    return {
        "match_id": "example",
        "forecast_id": "f",
        "source_revision": "r",
        "recorded_at": "2026-01-01T09:00:00Z",
        "player_points": {"0": 1, "1": 3},
        "player_components": {
            "0": {"bat_balls": 5, "bowl_legal_balls": 12, "fielding_points": 2},
            "1": {"bat_balls": 10, "bowl_legal_balls": 6, "fielding_points": 1},
        },
    }


def actual_components():
    return {
        "0": {"bat_balls": 4, "bowl_legal_balls": 6, "fielding_points": 0},
        "1": {"bat_balls": 8, "bowl_legal_balls": 12, "fielding_points": 3},
    }


def test_no_forecast_is_arithmetic_only_and_not_training_eligible():
    evidence = fixture()
    del evidence["match_id"]
    del evidence["contest_lock_at"]
    del evidence["result_at"]
    record = build_learning_record(evidence, "b", observed_at="2026-01-01T16:00:00Z")
    assert record["match_identity_status"] == "MISSING"
    assert record["error_decomposition"]["a"]["base_gap"] == 11
    assert record["error_decomposition"]["a"]["captain_bonus_gap"] == 11
    assert record["error_decomposition"]["a"]["vice_bonus_gap"] == 4.5
    assert not record["training_eligibility"]["eligible"]
    assert not record["eligible_as_pre_match_feature"]
    assert training_observations([record]) == []


def test_paired_forecast_exports_residuals_and_component_diagnostics():
    record = build_learning_record(
        fixture(), "b", frozen_forecast=forecast(), actual_performances=actual_components(),
        observed_at="2026-01-01T16:00:00Z",
    )
    assert record["training_eligibility"]["eligible"]
    assert record["forecast_error"]["summary"]["mae"] == 1.5
    assert len(record["player_residuals"]) == 2
    components = record["component_diagnostics"]
    assert components["status"] == "PAIRED_COMPONENT_RESIDUALS"
    assert components["players"][0]["bowl_legal_balls_prediction_minus_actual"] == 6
    assert components["players"][1]["fielding_points_prediction_minus_actual"] == -2
    observations = training_observations([record])
    assert len(observations) == 1
    assert observations[0]["target_scope"] == "POST_MATCH_RESIDUALS_ONLY_NOT_PRE_MATCH_FEATURES"
    calibration = fit_residual_calibration([record], fit_before="2026-01-02T00:00:00Z")
    assert calibration["status"] == "FIT_RESEARCH_ONLY"
    assert calibration["residual_bias_by_role"] == {"AR": 1.5}
    assert calibration["active_production_binding"] is False


def test_late_forecast_rejected_and_missing_identity_blocks_pairing():
    late = forecast()
    late["recorded_at"] = "2026-01-01T11:00:00Z"
    with pytest.raises(ValueError, match="chronology"):
        build_learning_record(fixture(), "b", frozen_forecast=late)
    evidence = fixture()
    del evidence["match_id"]
    record = build_learning_record(evidence, "b", frozen_forecast=forecast())
    assert record["forecast_error"]["status"] == "BLOCKED_MISSING_MATCH_IDENTITY_OR_CHRONOLOGY"
    assert not record["training_eligibility"]["eligible"]


def test_missing_components_are_not_treated_as_zero():
    record = build_learning_record(
        fixture(), "b", frozen_forecast=forecast(), actual_performances={},
        observed_at="2026-01-01T16:00:00Z",
    )
    assert record["component_diagnostics"]["status"] == "INSUFFICIENT_OVERLAPPING_COMPONENTS"
    assert record["component_diagnostics"]["players"] == []



def test_observation_cutoff_and_duplicate_records():
    record = build_learning_record(
        fixture(), "b", frozen_forecast=forecast(), observed_at="2026-01-03T16:00:00Z"
    )
    assert fit_residual_calibration([record, record], fit_before="2026-01-02T00:00:00Z")["player_residuals"] == 0
    assert fit_residual_calibration([record, record], fit_before="2026-01-04T00:00:00Z")["player_residuals"] == 2
    assert len(training_observations([record, record])) == 1


def test_tampered_learning_record_cannot_train():
    record = build_learning_record(
        fixture(), "b", frozen_forecast=forecast(), observed_at="2026-01-01T16:00:00Z"
    )
    changed = copy.deepcopy(record)
    changed["player_residuals"][0]["prediction_minus_actual"] = 100
    with pytest.raises(ValueError, match="digest mismatch"):
        fit_residual_calibration([changed])
    with pytest.raises(ValueError, match="digest mismatch"):
        training_observations([changed])


def test_observation_and_source_identity_are_validated():
    with pytest.raises(ValueError, match="Observation cannot precede"):
        build_learning_record(fixture(), "b", frozen_forecast=forecast(),
                              observed_at="2026-01-01T14:00:00Z")
    with pytest.raises(ValueError, match="Conflicting evidence identity"):
        build_learning_record(fixture(), "b", frozen_forecast=forecast(),
                              match_id="wrong")


def test_high_precision_model_expectations_are_accepted():
    model = forecast()
    model["player_points"]["0"] = 1.123456789
    record = build_learning_record(
        fixture(), "b", frozen_forecast=model, observed_at="2026-01-01T16:00:00Z"
    )
    assert record["player_residuals"][0]["prediction_minus_actual"] == pytest.approx(1.123456789)
    assert record["training_eligibility"]["eligible"]
