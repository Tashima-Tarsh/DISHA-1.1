"""Canonical ownership must survive downstream fantasy-engine transformations."""
from gl_engine.data_fusion import DataFusionPipeline
from gl_engine.routes.portal import extract_match_roster
from gl_engine.unique_engine import UniqueTeamEngine


def supplied_player():
    return {
        "id": "alpha", "name": "Alpha", "team": "HOM", "role": "BAT",
        "credits": 8.5, "projected_points": 60.0,
        "projected_ownership": 17.25, "ownership_available": True,
    }


def test_data_fusion_preserves_canonical_ownership_and_status(tmp_path):
    pipeline = DataFusionPipeline()
    pipeline.processed_dir = tmp_path
    row = pipeline.score_player_pool("fixture", [supplied_player()]).iloc[0]
    assert row["predicted_ownership"] == 17.25
    assert row["differential_score"] == round(60.0 / 17.25, 3)
    assert row["ownership_estimation_status"] == "CALLER_SUPPLIED_UNVERIFIED"


def test_unique_team_scoring_preserves_canonical_ownership():
    row = UniqueTeamEngine().calculate_differential_scores([supplied_player()])[0]
    assert row["projected_ownership"] == 17.25
    assert row["predicted_ownership"] == 17.25
    assert row["differential_score"] == round(60.0 / 17.25, 3)
    assert row["ownership_estimation_status"] == "CALLER_SUPPLIED_UNVERIFIED"


def test_unique_team_normalizes_legacy_predicted_ownership_once():
    engine = UniqueTeamEngine()
    row = engine.calculate_differential_scores([{**supplied_player(), "projected_ownership":None, "ownership_available":False, "predicted_ownership":17.25}])[0]
    assert row["predicted_ownership"] == 17.25
    assert row["ownership_estimation_status"] == "CALLER_SUPPLIED_UNVERIFIED"
    assert engine.calculate_differential_scores([row])[0]["predicted_ownership"] == 17.25


def test_saved_roster_retains_caller_supplied_ownership():
    match = {"lineups": [{"players": [supplied_player()]}]}
    row = extract_match_roster(match)[0]
    assert row["projected_ownership"] == 17.25
    assert row["ownership_available"] is True
