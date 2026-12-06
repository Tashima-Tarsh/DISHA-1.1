"""Regression coverage for PR30 cleanup; no live credentials or fake live evidence."""
from gl_engine.player_battles_mcp import PlayerBattlesMCPEngine
from gl_engine.daily_match_sync import DailyMatchSyncEngine
from gl_engine.official_scoring import RULE_VERSION, score_official
from edgeforge.score.dream11 import Dream11Scorer
from edge.score import BatLine, BowlLine, FieldLine, points


def test_legacy_matchup_never_substitutes_fixed_dossier():
    engine = PlayerBattlesMCPEngine()
    assert engine.matchups == []
    assert engine.query_h2h_battle("Abhishek Sharma", "Roston Chase") is None
    assert engine.get_venue_player_telemetry("Dubai") == []


def test_supplied_matchup_requires_exact_pair_and_observed_counts():
    row = dict(batter="A Smith", bowler="B Jones", balls=10, runs=8,
               dismissals=1, dots=3, fours=1, sixes=0)
    engine = PlayerBattlesMCPEngine([row])
    assert engine.query_h2h_battle("Smith", "Jones") is None
    assert engine.query_h2h_battle("A Smith", "B Jones").dot_balls == 3
    incomplete = dict(row)
    incomplete.pop("dots")
    assert PlayerBattlesMCPEngine([incomplete]).query_h2h_battle("A Smith", "B Jones") is None


def test_scorecard_fails_closed_without_explicit_crosswalk():
    result = DailyMatchSyncEngine().fetch_live_commentary_and_scorecard("fixture")
    assert result["status"] == "UNAVAILABLE"
    assert result["scorecard"] is None


def test_explicit_versioned_score_adapter_parity():
    expected = score_official(match_format="T20", runs=40, balls_faced=30, fours=4,
                              sixes=2, wickets=1, overs_bowled=2.4, runs_conceded=12)
    legacy = points(BatLine(runs=40, balls=30, fours=4, sixes=2),
                    BowlLine(balls=16, runs=12, wickets=1), FieldLine(), True,
                    rule_version=RULE_VERSION)
    edgeforge = Dream11Scorer().calculate(runs=40, balls_faced=30, fours=4, sixes=2,
                     wickets=1, overs_bowled=2.4, runs_conceded=12, rule_version=RULE_VERSION)
    assert legacy == edgeforge.total == expected["total_points"]
