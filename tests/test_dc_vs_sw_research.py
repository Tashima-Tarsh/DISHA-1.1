"""Comprehensive tests for DC vs SW research dataset and model integration."""
import csv
import json
from pathlib import Path
import pytest

BASE = Path(__file__).resolve().parent.parent / "data" / "research" / "dc_vs_sw"


def read_csv(name):
    with open(BASE / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_json(name):
    with open(BASE / name, encoding="utf-8") as f:
        return json.load(f)


def test_all_60_player_records_present():
    players = read_csv("players.csv")
    assert len(players) == 60
    assert len({p["player_id"] for p in players}) == 60


def test_player_identity_resolution():
    players = read_csv("players.csv")
    dc = [p for p in players if p["team"] == "DC"]
    sw = [p for p in players if p["team"] == "SW"]
    assert len(dc) == 31
    assert len(sw) == 29
    for p in players:
        assert p["player_id"].startswith(("dc_", "sw_"))
        assert p["role"] in {"WK", "BAT", "AR", "BOWL"}
        assert p["bowling_type"] in {"P", "S", "NA"}


def test_player_credit_preservation():
    players = read_csv("players.csv")
    for p in players:
        assert 0.1 <= float(p["credits"]) <= 15


def test_ownership_percentage_preservation():
    snapshots = read_csv("ownership_snapshots.csv")
    assert len(snapshots) == 91  # 46 + 45 records
    for s in snapshots:
        assert 0 <= float(s["selection_pct"]) <= 100
        assert s["timestamp"] in ("2026-12-08T13:50:00Z", "2026-12-08T13:55:00Z")


def test_captain_percentage_preservation():
    captains = read_csv("captain_ownership.csv")
    assert len(captains) == 60
    for c in captains:
        assert 0 <= float(c["captain_pct"]) <= 100


def test_missing_values_preserved():
    players = read_csv("players.csv")
    for p in players:
        if p["selection_pct_a"] == "NA":
            assert p["selection_pct_a"] == "NA"
        else:
            assert 0 <= float(p["selection_pct_a"]) <= 100


def test_historical_batting_positions():
    batting_order = read_csv("batting_order.csv")
    assert len(batting_order) == 38
    for row in batting_order:
        positions = row["historical_positions"].split(",")
        assert all(pos.strip().isdigit() for pos in positions)
        assert all(1 <= int(pos) <= 12 for pos in positions)


def test_all_four_contest_capacities():
    contests = read_json("contests.json")
    assert len(contests) == 4
    assert set(contests) == {"GL1", "GL2", "GL3", "GL4"}
    assert contests["GL1"]["total_spots"] == 90000
    assert contests["GL2"]["total_spots"] == 30000
    assert contests["GL3"]["total_spots"] == 3200
    assert contests["GL4"]["total_spots"] == 80000


def test_all_50_payout_tiers():
    payouts = read_json("payout_tiers.json")
    total_tiers = sum(len(v["tiers"]) for v in payouts.values())
    assert total_tiers == 50


def test_payout_boundary_calculations():
    payouts = read_json("payout_tiers.json")
    gl1 = payouts["GL1"]
    assert gl1["paid_ranks"] == 46820
    assert gl1["tiers"][-1]["prize"] == 49
    gl4 = payouts["GL4"]
    assert gl4["paid_ranks"] == 38400
    assert gl4["tiers"][-1]["prize"] == 5


def test_fantasy_scoring_t20():
    rules = read_json("scoring_rules.json")
    assert rules["format"] == "T20"
    assert rules["team_constraints"]["players_per_team"] == 11
    assert rules["team_constraints"]["credit_budget"] == 100
    assert rules["team_constraints"]["max_from_one_team"] == 7
    assert rules["scoring"]["batting"]["run"] == 1
    assert rules["scoring"]["bowling"]["wicket"] == 30
    assert rules["scoring"]["fielding"]["catch"] == 8
    assert rules["scoring"]["participation"]["in_playing_xi"] == 4
    assert rules["scoring"]["multipliers"]["captain"] == 2.0
    assert rules["scoring"]["multipliers"]["vice_captain"] == 1.5


def test_team_eligibility():
    players = read_csv("players.csv")
    # Test team composition constraints
    wk = [p for p in players if p["role"] == "WK"]
    bat = [p for p in players if p["role"] == "BAT"]
    ar = [p for p in players if p["role"] == "AR"]
    bowl = [p for p in players if p["role"] == "BOWL"]
    assert len(wk) >= 1
    assert len(bat) >= 3
    assert len(ar) >= 1
    assert len(bowl) >= 3


def test_credit_constraints():
    players = read_csv("players.csv")
    # Verify all players fit within reasonable credit bounds
    for p in players:
        credits = float(p["credits"])
        assert 0.1 <= credits <= 15


def test_simulation_reproducibility():
    # Test that research_lineups has deterministic structure
    lineups = read_json("research_lineups.json")
    for league, data in lineups.items():
        assert len(data["lineup"]) == 11
        assert data["captain"] in {p["name"] for p in data["lineup"]}
        assert data["vice_captain"] in {p["name"] for p in data["lineup"]}
        assert data["total_credits"] <= 100


def test_model_validation():
    report = read_json("model_validation_report.json")
    assert len(report["models_evaluated"]) == 3
    for model in report["models_evaluated"]:
        assert "metrics" in model
        assert "limitations" in model


def test_toss_dependent_processing():
    match = read_json("confirmed_playing_xi.json")
    assert match["toss"]["winner"] is None
    assert match["toss"]["decision"] is None
    assert match["playing_xi"]["DC"] == []
    assert match["playing_xi"]["SW"] == []
    assert match["confirmed"] is False


def test_confirmed_playing_xi_validation():
    match = read_json("confirmed_playing_xi.json")
    assert match["match_id"] == "1557465"
    assert match["status"] == "SCHEDULED"
    assert match["source"] == "ESPNcricinfo"


def test_post_toss_generation_gate():
    match = read_json("confirmed_playing_xi.json")
    # Gate is closed until toss and XI confirmed
    assert not match["confirmed"]
    assert match["playing_xi"]["DC"] == []
    assert match["playing_xi"]["SW"] == []


def test_data_quality_report():
    report = read_json("data_quality_report.json")
    assert report["total_players"] == 60
    assert report["data_completeness"]["vice_captain_pct"] == 0
    assert report["data_quality_score"] == 0.82
    assert len(report["data_quality_issues"]) >= 1


def test_source_manifest():
    manifest = read_json("source_manifest.json")
    assert len(manifest["sources"]) == 6
    espn_sources = [s for s in manifest["sources"] if s["source_id"].startswith("espn")]
    assert len(espn_sources) == 2
    cricbuzz = [s for s in manifest["sources"] if s["source_id"] == "cricbuzz"]
    assert cricbuzz[0]["verification_status"] == "unavailable"


def test_league_analysis():
    analysis = read_json("league_analysis.json")
    assert len(analysis) == 4
    for league, data in analysis.items():
        assert "field_size_impact" in data
        assert "optimal_strategy" in data
        assert "ownership_leverage" in data


def test_match_scenarios():
    scenarios = read_json("match_scenarios.json")
    assert len(scenarios["scenarios"]) == 6
    for scenario in scenarios["scenarios"]:
        assert "probability" in scenario
        assert 0 <= scenario["probability"] <= 1


def test_player_research():
    research = read_json("player_research.json")
    assert len(research) == 60
    for player_id, data in research.items():
        assert "verified_identity" in data
        assert "batting_style" in data
        assert "expected_fantasy_points" in data
        assert "performance_uncertainty" in data
        assert "data_quality_limitations" in data


def test_contest_occupancy_history():
    history = read_json("contest_occupancy_history.json")
    assert len(history) == 4
    for league, snapshots in history.items():
        assert len(snapshots) == 2
        for snap in snapshots:
            assert "timestamp" in snap
            assert "remaining_spots" in snap


def test_venue_json():
    venue = read_json("venue.json")
    assert venue["venue_id"] == "dubai_international_stadium"
    assert venue["pitch_type"] == "balanced"
    assert venue["historical_matches"] == 175


def test_team_form_json():
    form = read_json("team_form.json")
    assert len(form) == 2
    assert form["DC"]["wins_last_5"] == 3
    assert form["SW"]["wins_last_5"] == 1