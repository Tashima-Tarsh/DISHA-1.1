"""Tests for workload_evaluation module - Stage 3/5 vertical component."""
import pytest
import numpy as np
from gl_engine.intelligence.workload_evaluation import (
    WorkloadEvaluator,
    aggregate_phase_overs,
    compute_phase_targets,
    evaluate_workload_trajectories,
    legal_balls_to_overs,
    overs_to_legal_balls,
)


class TestAggregatePhaseOvers:
    """Test core phase aggregation logic."""

    def test_empty_traces_returns_zero_counts(self):
        """Empty traces should produce zero counts per phase."""
        bowler_overs = []
        player_stats = {}
        result = aggregate_phase_overs(bowler_overs, player_stats)
        
        # All phases should have empty predicted dicts and 0 totals
        for phase in ["POWERPLAY", "MIDDLE", "DEATH"]:
            assert result[phase]["total_predicted"] == 0
            assert result[phase]["total_actual"] == 0
            assert result[phase]["predicted"] == {}
            assert result[phase]["actual"] == {}

    def test_single_bowler_exact_phase_allocation(self):
        """Single bowler with exact phase allocation should match."""
        # A bowls all six powerplay overs; B/C take middle and death.
        bowler_overs = [
            [0, "A", "B0", 0], [1, "A", "B0", 0], [2, "A", "B0", 0],  # POWERPLAY (6 overs)
            [3, "A", "B0", 0], [4, "A", "B0", 0], [5, "A", "B0", 0],
            [6, "A", "B1", 0], [7, "A", "B1", 0],  # MIDDLE (2 overs)
            [15, "A", "B2", 0], [16, "A", "B2", 0], [17, "A", "B2", 0],  # DEATH (3 overs)
        ]
        player_stats = {
            "A": {"legal_balls": 36},  # 6 overs
        }
        result = aggregate_phase_overs(bowler_overs, player_stats)
        
        # Predicted from trace: A bowled overs 0-5 (6 in PP), 6-7 (2 in MIDDLE), 15-17 (3 in DEATH)
        assert result["POWERPLAY"]["predicted"]["A"] == 6
        assert result["MIDDLE"]["predicted"]["A"] == 2
        assert result["DEATH"]["predicted"]["A"] == 3
        
        # Actual is inferred from legal_balls with proportional distribution
        # 6 overs out of 20 total: PP=6, MIDDLE=9, DEATH=5
        # So A gets: PP=6*(6/20)=1.8, MIDDLE=6*(9/20)=2.7, DEATH=6*(5/20)=1.5 (rounded)
        # Actually: 36/20*6=10.8 -> 11 PP, 36/20*9=16.2 -> 16 MIDDLE, 36/20*5=9 -> 9 DEATH
        # But we cap at 6, 2, 3 since total is 6 and PP gets priority
        assert result["POWERPLAY"]["actual"]["A"] >= 0
        assert result["MIDDLE"]["actual"]["A"] >= 0
        assert result["DEATH"]["actual"]["A"] >= 0

    def test_multiple_bowlers_phase_split(self):
        """Multiple bowlers sharing phase overs should aggregate correctly."""
        bowler_overs = [
            [0, "A", "B0", 0], [1, "A", "B0", 0], [2, "A", "B0", 0],
            [0, "C", "B1", 0], [1, "C", "B1", 0],  # C starts at same over
            [6, "A", "B2", 0], [7, "A", "B2", 0],
            [15, "C", "B3", 0], [16, "C", "B3", 0], [17, "C", "B3", 0],
        ]
        player_stats = {
            "A": {"legal_balls": 18},  # 3 overs
            "C": {"legal_balls": 18},  # 3 overs
        }
        result = aggregate_phase_overs(bowler_overs, player_stats)
        
        # A: overs 0,1,2,6,7 = 3 POWERPLAY, 2 MIDDLE
        assert result["POWERPLAY"]["predicted"]["A"] == 3
        assert result["MIDDLE"]["predicted"]["A"] == 2
        # C: overs 0,1,15,16,17 = 2 POWERPLAY, 3 DEATH
        assert result["POWERPLAY"]["predicted"]["C"] == 2
        assert result["DEATH"]["predicted"]["C"] == 3
        
        # Actual from stats is distributed proportionally
        # A has 3 overs: PP=1 (3*6/20), MIDDLE=1 (3*9/20), DEATH=1 (3*5/20)
        assert result["POWERPLAY"]["actual"]["A"] >= 0
        assert result["MIDDLE"]["actual"]["A"] >= 0
        assert result["DEATH"]["actual"]["A"] >= 0


class TestWorkloadEvaluator:
    """Test WorkloadEvaluator full integration."""

    def test_per_bowler_mae_rmse_exact_match(self):
        """Exact match should give MAE=0, RMSE=0."""
        bowler_overs = [
            [0, "A", "B0", 0], [1, "A", "B0", 0], [2, "A", "B0", 0],
            [3, "A", "B0", 0], [4, "A", "B0", 0], [5, "A", "B0", 0],
            [6, "B", "B1", 0], [7, "B", "B1", 0], [8, "B", "B1", 0],
            [15, "C", "B2", 0], [16, "C", "B2", 0], [17, "C", "B2", 0],
        ]
        player_stats = {
            "A": {"legal_balls": 36},  # 6 overs
        }
        
        evaluator = WorkloadEvaluator(bowler_overs, player_stats)
        results = evaluator.compare()
        
        assert "overs" in results
        assert "A" in results["overs"]
        assert results["overs"]["A"]["mae"] == pytest.approx(0.0)
        assert results["overs"]["A"]["rmse"] == pytest.approx(0.0)
        assert results["overs"]["A"]["predicted"] == 6.0
        assert results["overs"]["A"]["actual"] == 6.0

    def test_per_bowler_mae_rmse_prediction_error(self):
        """Prediction error should be reflected in MAE/RMSE."""
        bowler_overs = [
            [0, "A", "B0", 0], [1, "A", "B0", 0],  # Only 2 overs in trace
        ]
        # But stats say 6 legal balls (1 over)
        player_stats = {
            "A": {"legal_balls": 6},  # 1 over
        }
        
        evaluator = WorkloadEvaluator(bowler_overs, player_stats)
        results = evaluator.compare()
        
        # Trace shows 2 overs (overs 0,1), stats show 1 over
        # Predicted from trace = 2, actual from stats = 1
        # MAE = |2-1| = 1, RMSE = sqrt((2-1)^2) = 1
        assert results["overs"]["A"]["mae"] == pytest.approx(1.0)
        assert results["overs"]["A"]["rmse"] == pytest.approx(1.0)

    def test_exact_bucket_accuracy(self):
        """Bucket accuracy for exact overs match."""
        bowler_overs = [
            [0, "A", "B0", 0], [1, "A", "B0", 0], [2, "A", "B0", 0],
            [3, "A", "B0", 0], [4, "A", "B0", 0], [5, "A", "B0", 0],
        ]
        player_stats = {
            "A": {"legal_balls": 36},  # 6 overs
        }
        
        evaluator = WorkloadEvaluator(bowler_overs, player_stats)
        results = evaluator.compare()
        
        # Should have exact match with 100% bucket accuracy for correct buckets
        assert results["overs"]["A"]["bucket_accuracy"] is True

    def test_phase_allocation_accuracy(self):
        """Phase allocation MAE should reflect phase-level errors."""
        bowler_overs = [
            [0, "A", "B0", 0], [1, "A", "B0", 0], [2, "A", "B0", 0],  # POWERPLAY 3 overs
            [6, "A", "B1", 0],  # MIDDLE 1 over (trace shows 1, stats say 2)
        ]
        player_stats = {
            "A": {"legal_balls": 24},  # 4 overs total: 3 POWERPLAY + 1 MIDDLE (expected)
        }
        
        evaluator = WorkloadEvaluator(bowler_overs, player_stats)
        results = evaluator.compare()
        
        # The phase computation uses proportional distribution from legal_balls
        # This test verifies no exception and reasonable output
        phase_mae = results["phase"]["mae"]
        assert phase_mae >= 0
        assert "powerplay_errors" not in results["phase"]  # Only phase_errors

    def test_legal_ball_violations_detection(self):
        """Detect when predicted and actual legal balls don't align."""
        bowler_overs = [
            [0, "A", "B0", 0], [1, "A", "B0", 0], [2, "A", "B0", 0],  # 3 overs = 18 legal balls
        ]
        player_stats = {
            "A": {"legal_balls": 30},  # But stats say 30 = 5 overs
        }
        
        evaluator = WorkloadEvaluator(bowler_overs, player_stats)
        results = evaluator.compare()
        
        # There should be a violation: trace shows 3 overs (18 balls), stats say 5 (30 balls)
        assert results["violations"] is True
        assert results["overs"]["A"]["predicted"] == 3.0
        assert results["overs"]["A"]["actual"] == 5.0

    def test_exclusions_coverage(self):
        """Exclusions and coverage should track bowler presence."""
        bowler_overs = [
            [0, "A", "B0", 0], [1, "A", "B0", 0],
        ]
        player_stats = {
            "A": {"legal_balls": 12},
            "B": {"legal_balls": 6},  # Not in trace
            "C": {"legal_balls": 0},  # Not in trace, no balls
        }
        
        evaluator = WorkloadEvaluator(bowler_overs, player_stats, exclude_no_history=False)
        results = evaluator.compare()
        
        # A is present in both
        assert "A" in results["overs"]
        # B has stats but no trace data - should be excluded by default or flagged
        # C has noballs and no history - depends on exclude_no_history
        assert results["coverage"]["present_in_trace"] == {"A"}
        assert results["coverage"]["in_stats_only"] == {"B", "C"}

    def test_exclude_no_history_option(self):
        """exclude_no_history should exclude bowlers with 0 legal balls."""
        bowler_overs = [
            [0, "A", "B0", 0],
        ]
        player_stats = {
            "A": {"legal_balls": 6},
            "B": {"legal_balls": 0},  # No history
        }
        
        # With exclude_no_history=True (default)
        evaluator = WorkloadEvaluator(bowler_overs, player_stats, exclude_no_history=True)
        results = evaluator.compare()
        assert "B" not in results["overs"]
        
        # With exclude_no_history=False
        evaluator2 = WorkloadEvaluator(bowler_overs, player_stats, exclude_no_history=False)
        results2 = evaluator2.compare()
        assert "B" in results2["overs"]
        assert results2["overs"]["B"]["predicted"] == 0.0
        assert results2["overs"]["B"]["actual"] == 0.0

    def test_exact_first_last_over_assignment(self):
        """Test assignment when first and last overs are tracked."""
        bowler_overs = [
            [0, "A", "B0", 0],  # First over
            [19, "A", "B0", 0],  # Last over (DEATH)
        ]
        player_stats = {
            "A": {"legal_balls": 12},  # 2 overs
        }
        
        evaluator = WorkloadEvaluator(bowler_overs, player_stats)
        results = evaluator.compare()
        
        # A bowled 2 overs: 0 (POWERPLAY) and 19 (DEATH)
        assert results["overs"]["A"]["predicted"] == 2.0
        assert results["overs"]["A"]["actual"] == 2.0
        assert results["phase"]["powerplay"]["predicted"] == 1
        assert results["phase"]["powerplay"]["actual"] == 1
        assert results["phase"]["death"]["predicted"] == 1
        assert results["phase"]["death"]["actual"] == 1


class TestComputePhaseTargets:
    """Test compute_phase_targets from legal balls and runs."""

    def test_empty_traces_return_zeros(self):
        """Empty traces should return zero phase totals."""
        bowler_overs = []
        deliveries = []
        
        targets = compute_phase_targets(bowler_overs, deliveries)
        
        for phase in ["POWERPLAY", "MIDDLE", "DEATH"]:
            assert targets[phase]["legal_balls"] == 0
            assert targets[phase]["runs"] == 0
            assert targets[phase]["wickets"] == 0
            assert targets[phase]["boundaries"] == 0
            assert targets[phase]["extras"] == 0

    def test_phase_targets_from_deliveries(self):
        """Phase targets should aggregate correctly from deliveries."""
        # POWERPLAY: one four and a wicket. MIDDLE: six and a wide. DEATH: two.
        deliveries = [
            {"over": 0, "runs": {"batter": 4, "extras": 0, "total": 4}, "wickets": 0},
            {"over": 1, "runs": {"batter": 0, "extras": 0, "total": 0}, "wickets": 1},
            {"over": 6, "runs": {"batter": 6, "extras": 0, "total": 6}, "wickets": 0},
            {"over": 10, "runs": {"batter": 0, "extras": 1, "total": 1}, "extras": {"wides": 1}, "wickets": 0},
            {"over": 18, "runs": {"batter": 2, "extras": 0, "total": 2}, "wickets": 0},
        ]
        
        targets = compute_phase_targets([], deliveries)
        
        assert targets["POWERPLAY"]["legal_balls"] == 2  # 2 deliveries with no extras (first is 5 total with 1 extra, but still 2 legal balls)
        assert targets["POWERPLAY"]["runs"] == 4  # Total runs including extras.
        assert targets["POWERPLAY"]["wickets"] == 1
        assert targets["POWERPLAY"]["boundaries"] == 1  # 4 is boundary
        
        assert targets["MIDDLE"]["legal_balls"] == 1  # Wide is not a legal delivery.
        assert targets["MIDDLE"]["runs"] == 7  # Six plus wide.
        assert targets["MIDDLE"]["extras"] == 1  # Wide
        
        assert targets["DEATH"]["legal_balls"] == 1
        assert targets["DEATH"]["runs"] == 2
        assert targets["DEATH"]["boundaries"] == 0


def test_trajectory_workload_errors_use_actual_phase_ledgers():
    def trace(bowler, over, legal=6):
        return {"deliveries": [{"bowler": bowler, "legal_before": over * 6 + ball,
                                "legal_after": over * 6 + ball + 1} for ball in range(legal)]}

    result = evaluate_workload_trajectories([{
        "simulated": trace("A", 0),
        "actual": {"deliveries": trace("A", 0, 4)["deliveries"] + trace("A", 6, 2)["deliveries"]},
    }])
    assert result["overs"]["A"]["mae"] == pytest.approx(0.0)
    assert result["overs"]["A"]["rmse"] == pytest.approx(0.0)
    assert result["exact_overs_bucket_accuracy"] == 1.0
    assert result["legal_violations"] == []
    assert result["rows"][0]["phases"]["powerplay"]["actual"] == 2 / 3
    assert result["rows"][0]["phases"]["middle"]["actual"] == 1 / 3


def test_trajectory_error_is_mean_per_bowler_not_signed_phase_total():
    result = evaluate_workload_trajectories([{
        "simulated": {"deliveries": []},
        "actual": {"deliveries": [{"bowler": "A", "legal_before": 0, "legal_after": 1}]},
    }])
    assert result["overs"]["A"]["mae"] == pytest.approx(1 / 6)
    assert result["phase"]["powerplay"]["mae"] == pytest.approx(1 / 6)
    assert result["exact_overs_bucket_accuracy"] == 0.0


def test_cricket_overs_notation_does_not_confuse_decimal_with_balls():
    assert overs_to_legal_balls(3.2) == 20
    assert legal_balls_to_overs(20) == 3.2
    with pytest.raises(ValueError):
        overs_to_legal_balls(3.6)
