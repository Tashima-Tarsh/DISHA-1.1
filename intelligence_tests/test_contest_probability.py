import copy
import math

import pytest

from gl_engine.intelligence.contest_probability import evaluate_forecast, forecast_artifact
from gl_engine.intelligence.contest_outcome import entry_ids_digest


def team(mode):
    report = {"constraints_verified": True,
              "players": [{"id": str(i)} for i in range(11)],
              "captain": "0", "vice_captain": "1"}
    if mode == "MODELED_CONTEST":
        report["modeled_rank_estimate"] = {
            "status": "MODELED_FULL_CONTEST_NOT_OBSERVED_OR_CALIBRATED",
            "contest_spots": 3, "generated_opponent_entries": 2,
            "scenario_partition": "AUDIT_ONLY", "selection_and_audit_fields_independent": True,
            "sole_rank_one_frequency": .25, "tied_rank_one_frequency": .125,
            "top_5_frequency": 1.0, "top_10_frequency": 1.0,
            "expected_rank": 2.0, "top_1_percent_frequency": .375,
        }
    else:
        report["rank_estimate"] = {
            "scenario_partition": "AUDIT_ONLY", "expected_entries": 3,
            "field_coverage": "CALLER_ATTESTED_COUNT_MATCH",
            "sole_rank_one_probability": .25, "tied_first_probability": .125,
            "top_5_probability": 1.0,
            "probabilities": {"top_10": {"probability": 1.0}, "top_1_percent": {"probability": .375}},
        }
    return {"kind": "team", "record_id": "team1", "forecast_id": "analysis1", "match_id": "match1",
            "recorded_at": "2026-01-01T09:00:00Z", "report": report,
            "request": {"contest_field_evidence": {"target_entry_id": "mine",
                                                   "entry_ids_sha256": entry_ids_digest(["mine", "other", "other2"])} if mode == "OBSERVED_CONTEST_FIELD" else {}}
}


def analysis():
    return {"kind": "analysis", "record_id": "analysis1", "match_id": "match1", "recorded_at": "2026-01-01T08:00:00Z"}


def test_modeled_prelock_probabilities_are_frozen_and_evaluated():
    forecast = forecast_artifact(team("MODELED_CONTEST"), analysis(), mode="MODELED_CONTEST",
                                 contest_lock_at="2026-01-01T10:00:00Z", expected_entries=3)
    assert forecast["probabilities"] == {"sole_first": .25, "tied_first": .125, "top_5": 1.0, "top_10": 1.0, "top_1_percent": .375}
    assert forecast["guaranteed_win"] is False
    assert len(forecast["forecast_sha256"]) == 64
    result = evaluate_forecast(forecast, result_at="2026-01-01T15:00:00Z", result_source="synthetic completed leaderboard",
                                target_entry_id="mine", entries=[{"entry_id": "mine", "actual_points": 100},
                                                                 {"entry_id": "other", "actual_points": 90},
                                                                 {"entry_id": "other2", "actual_points": 80}])
    assert result["actual_rank"] == 1 and result["sole_rank_one"]
    assert result["metrics"]["sole_first"]["brier"] == .5625
    assert result["metrics"]["tied_first"]["brier"] == .015625
    assert result["metrics"]["sole_first"]["log_loss"] == pytest.approx(-math.log(.25))
    assert result["metrics"]["top_1_percent"]["brier"] == .390625


def test_observed_field_ties_and_incomplete_leaderboard_rejected():
    forecast = forecast_artifact(team("OBSERVED_CONTEST_FIELD"), analysis(), mode="OBSERVED_CONTEST_FIELD",
                                 contest_lock_at="2026-01-01T10:00:00Z", expected_entries=3)
    result = evaluate_forecast(forecast, result_at="2026-01-01T15:00:00Z", result_source="synthetic completed leaderboard",
                                target_entry_id="mine", entries=[{"entry_id": "mine", "actual_points": 100},
                                                                 {"entry_id": "other", "actual_points": 100},
                                                                 {"entry_id": "other2", "actual_points": 80}])
    assert result["tied_rank_one"] and not result["sole_rank_one"]
    assert result["metrics"]["tied_first"]["brier"] == .765625
    with pytest.raises(ValueError, match="Complete leaderboard"):
        evaluate_forecast(forecast, result_at="2026-01-01T15:00:00Z", result_source="partial",
                          target_entry_id="mine", entries=[{"entry_id": "mine", "actual_points": 100}])


def test_forecast_rejects_late_or_mismatched_inputs():
    with pytest.raises(ValueError, match="before contest lock"):
        forecast_artifact(team("MODELED_CONTEST"), analysis(), mode="MODELED_CONTEST",
                          contest_lock_at="2026-01-01T09:00:00Z", expected_entries=3)
    late = team("MODELED_CONTEST")
    late["report"]["modeled_rank_estimate"]["contest_spots"] = 4
    with pytest.raises(ValueError, match="Matching independently generated"):
        forecast_artifact(late, analysis(), mode="MODELED_CONTEST",
                          contest_lock_at="2026-01-01T10:00:00Z", expected_entries=3)



@pytest.mark.parametrize("changes", [
    {"sole_rank_one_frequency": .9, "tied_rank_one_frequency": .2},
    {"top_5_frequency": .8},
    {"top_1_percent_frequency": .6},
])
def test_reject_incoherent_rank_probabilities(changes):
    candidate = team("MODELED_CONTEST")
    candidate["report"]["modeled_rank_estimate"].update(changes)
    with pytest.raises(ValueError, match="probabilities"):
        forecast_artifact(candidate, analysis(), mode="MODELED_CONTEST",
                          contest_lock_at="2026-01-01T10:00:00Z", expected_entries=3)


def test_reject_modified_frozen_probability_payload():
    frozen = forecast_artifact(team("MODELED_CONTEST"), analysis(), mode="MODELED_CONTEST",
                               contest_lock_at="2026-01-01T10:00:00Z", expected_entries=3)
    frozen["probabilities"]["sole_first"] = .01
    with pytest.raises(ValueError, match="digest mismatch"):
        evaluate_forecast(frozen, result_at="2026-01-01T15:00:00Z", result_source="synthetic",
                          target_entry_id="mine", entries=[
                              {"entry_id": "mine", "actual_points": 100},
                              {"entry_id": "other", "actual_points": 90},
                              {"entry_id": "other2", "actual_points": 80}])
