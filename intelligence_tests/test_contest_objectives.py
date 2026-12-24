"""Requested Grand League objectives; synthetic arithmetic, not contest evidence."""
import numpy as np
import pytest

from gl_engine.intelligence.contest_cohort_calibration import aggregate
from gl_engine.intelligence.contest_probability import (
    RANK_BANDS, evaluate_forecast, forecast_artifact,
)
from gl_engine.intelligence.contest_rank import estimate_rank
from gl_engine.intelligence.generated_contest import evaluate
from gl_engine.intelligence.rank_walk_forward import cutoffs


def test_all_requested_bands_use_exact_field_size_cutoffs():
    assert cutoffs(100_000) == {
        "rank_1": 1, "top_5": 5, "top_10": 10, "top_100": 100,
        "top_003_percent": 30, "top_1_percent": 1000,
    }
    assert cutoffs(500_000)["top_003_percent"] == 150
    assert cutoffs(1_000_000)["top_003_percent"] == 300
    assert cutoffs(2_500_000)["top_003_percent"] == 750
    assert cutoffs(5_000_000)["top_003_percent"] == 1500
    assert cutoffs(10_000_000)["top_003_percent"] == 3000
    assert cutoffs(3)["top_003_percent"] == 1
    assert set(RANK_BANDS) == {
        "sole_first", "tied_first", "top_5", "top_10", "top_100",
        "top_003_percent", "top_1_percent",
    }


def test_generated_field_separates_sole_shared_first_and_tail_objectives():
    field = np.tile(np.arange(1., 100_001.), (3, 1))
    result = evaluate(field, np.array([100_001., 100_000., 99_901.]))
    assert result["sole_first"] == 1
    assert result["first_including_ties"] == 2
    assert result["tied_first"] == 1
    assert result["top_100"] == 3
    assert result["top_003_percent"] == 2
    assert result["top_1_percent"] == 3
    assert result["top_100_mcse"] == 0
    assert result["top_003_percent_mcse"] == pytest.approx(np.sqrt(2 / 3 * 1 / 3 / 3))


def test_large_exact_scores_keep_ties_and_rank_30_boundary():
    field = np.tile(np.arange(1., 100_000.), (4, 1))
    result = evaluate(field, [100_001., 99_999., 99_970., 99_969.])
    assert result["sole_first"] == 1
    assert result["tied_first"] == 1
    assert result["first_including_ties"] == 2
    assert result["top_003_percent"] == 3
    assert result["expected_rank"] == pytest.approx(15.75)


def test_empirical_rank_reports_top_100_and_exact_point_zero_three_percent():
    ids = [f"p{i}" for i in range(22)]
    samples = np.zeros((24, 22))
    samples[:, 11:] = 99_000
    entries = [{"entry_id": "mine", "player_ids": ids[:11], "captain_id": "p0",
                "vice_captain_id": "p1", "mine": True, "observed_at": "2026-01-01T08:00:00Z"}]
    for i in range(30):
        entries.append({"entry_id": f"higher-{i}", "player_ids": ids[:11], "captain_id": "p0",
                        "vice_captain_id": "p1", "mine": False, "observed_at": "2026-01-01T08:00:00Z"})
    entries.append({"entry_id": "lower", "player_ids": ids[11:], "captain_id": "p11",
                    "vice_captain_id": "p12", "mine": False, "observed_at": "2026-01-01T08:00:00Z"})
    result = estimate_rank(samples, ids, entries, source="synthetic field",
                           forecast_cutoff="2026-01-01T09:00:00Z",
                           field_observed_at="2026-01-01T08:00:00Z")
    assert result["opponent_entries"] == 31
    assert result["rank_1_including_ties_probability"] == 0
    assert result["probabilities"]["top_100"]["count"] == 24
    assert result["probabilities"]["top_003_percent"]["count"] == 0
    assert result["objective_cutoffs"]["top_003_percent"] == 1
    assert result["objective_cutoffs"]["top_100"] == 32


def saved_team():
    return {"kind": "team", "record_id": "t", "forecast_id": "a", "match_id": "m",
            "recorded_at": "2026-01-01T09:00:00Z", "request": {},
            "report": {"players": [{"id": str(i)} for i in range(11)],
                       "captain": "0", "vice_captain": "1",
                       "modeled_rank_estimate": {
                           "status": "MODELED_FULL_CONTEST_NOT_OBSERVED_OR_CALIBRATED",
                           "contest_spots": 100_000, "generated_opponent_entries": 99_999,
                           "scenario_partition": "AUDIT_ONLY",
                           "selection_and_audit_fields_independent": True,
                           "sole_rank_one_frequency": .01, "tied_rank_one_frequency": .02,
                           "top_5_frequency": .10, "top_10_frequency": .20,
                           "top_100_frequency": .40, "top_003_percent_frequency": .25,
                           "top_1_percent_frequency": .60}}}


def analysis():
    return {"kind": "analysis", "record_id": "a", "match_id": "m",
            "recorded_at": "2026-01-01T08:00:00Z"}


def test_frozen_forecast_and_completed_leaderboard_score_each_objective():
    forecast = forecast_artifact(saved_team(), analysis(), mode="MODELED_CONTEST",
                                 contest_lock_at="2026-01-01T10:00:00Z", expected_entries=100_000)
    assert forecast["schema"] == "disha.contest.probability-forecast.v2"
    assert forecast["probabilities"]["top_003_percent"] == .25
    assert forecast["objective_cutoffs"]["top_003_percent"] == 30
    result = evaluate_forecast(forecast, result_at="2026-01-01T15:00:00Z",
                               result_source="synthetic completed leaderboard", target_entry_id="mine",
                               entries=[{"entry_id": "mine", "actual_points": 99}] + [
                                   {"entry_id": f"o{i}", "actual_points": 100 if i < 40 else 98}
                                   for i in range(99_999)])
    assert result["actual_rank"] == 41
    assert result["actual_outcomes"]["top_100"] is True
    assert result["actual_outcomes"]["top_003_percent"] is False
    assert result["metrics"]["top_100"]["brier"] == pytest.approx(.36)
    assert result["metrics"]["top_003_percent"]["brier"] == pytest.approx(.0625)


def test_legacy_forecast_keeps_new_bands_unavailable_not_zero():
    team = saved_team()
    for key in ("top_100_frequency", "top_003_percent_frequency"):
        del team["report"]["modeled_rank_estimate"][key]
    forecast = forecast_artifact(team, analysis(), mode="MODELED_CONTEST",
                                 contest_lock_at="2026-01-01T10:00:00Z", expected_entries=100_000)
    assert forecast["schema"] == "disha.contest.probability-forecast.v1"
    assert "top_100" not in forecast["probabilities"]
    assert "top_003_percent" not in forecast["probabilities"]
    assert set(forecast["unsupported_bands"]) == {"top_100", "top_003_percent"}
    result = evaluate_forecast(forecast, result_at="2026-01-01T15:00:00Z",
                               result_source="synthetic completed leaderboard", target_entry_id="mine",
                               entries=[{"entry_id": "mine", "actual_points": 100},
                                        *[{"entry_id": f"o{i}", "actual_points": 90} for i in range(99_999)]])
    assert result["metrics"]["top_100"] == {"predicted_probability": None, "actual": True,
                                             "brier": None, "log_loss": None}


def test_aggregate_reports_new_bands_and_keeps_them_unsupported_for_legacy():
    def record(contest, include_new):
        calibration = {
            "status": "SINGLE_MODELED_CONTEST_CALIBRATION_OBSERVATION",
            "predicted_sole_probability": .01, "predicted_tied_probability": .02,
            "predicted_top_5_probability": .10, "predicted_top_10_probability": .20,
            "predicted_top_100_probability": .40, "predicted_top_003_percent_probability": .25,
            "predicted_top_1_percent_probability": .60,
        }
        if not include_new:
            for key in ("predicted_top_100_probability", "predicted_top_003_percent_probability"):
                del calibration[key]
        return {"kind": "result", "report": {
            "status": "COMPLETE_SUPPLIED_LEADERBOARD_RECONCILED", "result_source": "caller-attested export",
            "platform": "Dream11", "contest_id": contest, "match_id": "example",
            "observed_entries": 100_000, "expected_entries": 100_000,
            "selection_and_score_reconciled": True, "team_recorded_at": "2026-01-01T09:00:00Z",
            "contest_lock_at": "2026-01-01T10:00:00Z", "result_at": "2026-01-01T15:00:00Z",
            "rank": 41, "sole_rank_one": False, "tied_rank_one": False, "calibration": calibration}}
    metrics = aggregate([record("new", True), record("legacy", False)])["groups"]["SINGLE_MODELED_CONTEST_CALIBRATION_OBSERVATION"]
    assert metrics["top_100"]["contests"] == 1
    assert metrics["top_100"]["brier"] == pytest.approx(.36)
    assert metrics["top_003_percent"]["contests"] == 1
    assert metrics["top_003_percent"]["brier"] == pytest.approx(.0625)
    legacy = aggregate([record("legacy", False)])["groups"]["SINGLE_MODELED_CONTEST_CALIBRATION_OBSERVATION"]
    assert legacy["top_100"]["status"] == "UNSUPPORTED_LEGACY_RECORDS"
    assert legacy["top_003_percent"]["status"] == "UNSUPPORTED_LEGACY_RECORDS"
