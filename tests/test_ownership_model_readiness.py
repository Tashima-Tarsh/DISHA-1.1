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


def test_calibrator_fits_earlier_matches_and_evaluates_unseen_later_matches():
    from gl_engine.intelligence.ownership_calibration import fit_ownership_candidate, predict
    rows=[]
    for match in range(1,13):
        for player in range(12):
            x=10+5*player
            day=f"2026-01-{match:02}"
            rows.append({"match_id":f"m{match}","player_id":str(player),"prior_selection_pct":x,
                         "selection_pct":10+0.6*x,"source":"test-only simulated source",
                         "prior_frozen_at":day+"T10:00:00Z","observed_at":day+"T11:00:00Z",
                         "contest_lock_at":day+"T12:00:00Z","source_sha256":"a"*64,"prior_sha256":"b"*64})
    report=fit_ownership_candidate(rows)
    assert report["status"]=="HELDOUT_BASELINE_IMPROVED"
    assert len(report["train_matches"])==8 and len(report["holdout_matches"])==4
    assert not set(report["train_matches"]) & set(report["holdout_matches"])
    assert report["metrics"]["calibrated_mse"] < report["metrics"]["baseline_mse"]
    assert abs(predict(report["candidate"],50)-40)<1
    assert report["production_eligible"] is False
    for row in rows:
        row["observed_at"]=row["contest_lock_at"]
    assert fit_ownership_candidate(rows)["candidate"] is None
