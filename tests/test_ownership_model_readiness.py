"""Model readiness is evidence-gated; no name-and-metrics promotion."""
import json

from gl_engine.intelligence.model_evidence_readiness import evaluate_observed_ownership, evaluate_rank_records


def test_ownership_readiness_blocks_sparse_snapshots_without_forward_holdout():
    report=evaluate_observed_ownership([{"match_id":"one","observed_at":"2026-01-01T00:00:00Z","player_id":"a","selection_pct":20.0,"source":"authorized public export"}])
    assert report["status"]=="BLOCKED_INSUFFICIENT_FORWARD_EVIDENCE"
    assert report["production_eligible"] is False
    assert "distinct_matches" in report["observed"]
    assert "forward_holdout" in report["missing_evidence"]


def test_rank_readiness_runs_real_walk_forward_but_does_not_promote_without_acceptance():
    result=evaluate_rank_records([])
    assert result["status"]=="BLOCKED_NO_QUALIFYING_CONTEST_OUTCOMES"
    assert result["actual_contest_rank_calibrated"] is False
    assert result["guaranteed_rank_one"] is False


def test_real_records_are_not_synthetic_or_marked_calibrated():
    result=evaluate_rank_records([{"kind":"result","report":{"status":"COMPLETE_SUPPLIED_LEADERBOARD_RECONCILED","result_source":"synthetic fixture"}}])
    assert result["actual_contest_rank_calibrated"] is False
    assert result["qualifying_records"]==0
