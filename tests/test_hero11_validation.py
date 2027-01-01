"""Tests for optional Polars/Pandera Hero11 analytics and Fixture toss guard."""
import pytest
from pydantic import ValidationError

from gl_engine.intelligence.pipeline import Fixture


def _sample_players(count=12):
    roles = ["WK", "BAT", "AR", "BOWL"]
    rows = []
    for i in range(count):
        rows.append(
            {
                "team": "HEA" if i < count // 2 else "HUR",
                "name": f"Player {i}",
                "role": roles[i % 4],
                "credits": 8.0,
                "sel_pct": round(1100.0 / count, 2),
                "c_pct": round(100.0 / count, 2),
                "vc_pct": round(100.0 / count, 2),
            }
        )
    return rows


def test_fixture_rejects_team_a_b_when_toss_batting_first_is_b():
    players = [{"id": str(i), "name": f"P{i}"} for i in range(22)]
    with pytest.raises(ValidationError, match="batting_first"):
        Fixture.model_validate(
            {
                "match_id": "m-toss-b",
                "match_date": "2027-01-01",
                "gender": "male",
                "format": "T20",
                "source": "unit test",
                "xi_confirmed": True,
                "batting_first_confirmed": True,
                "toss": {"winner": "B", "decision": "bat", "batting_first": "B"},
                "team_a": players[:11],
                "team_b": players[11:],
            }
        )


def test_pandera_validates_clean_hero11_table_and_rejects_bad_rows():
    pytest.importorskip("pandera")
    pytest.importorskip("polars")
    from gl_engine.intelligence.hero11_validation import validate_hero11_player_table

    res = validate_hero11_player_table(_sample_players(12))
    assert res["valid"] is True
    assert res["rows"] == 12

    bad = _sample_players(12)
    bad[0]["sel_pct"] = 140.0
    with pytest.raises(Exception):
        validate_hero11_player_table(bad)

    dup = _sample_players(12)
    dup[1]["team"] = dup[0]["team"]
    dup[1]["name"] = dup[0]["name"]
    with pytest.raises(Exception):
        validate_hero11_player_table(dup)


def test_polars_leaderboard_summary_counts_dups_and_ownership():
    pytest.importorskip("polars")
    pytest.importorskip("pandera")
    from gl_engine.intelligence.hero11_validation import summarize_hero11_leaderboard_polars

    xi1 = [f"P{i}" for i in range(11)]
    xi2 = [f"P{i}" for i in range(10)] + ["P11"]
    rows = [
        {"captain": "P0", "vice_captain": "P1", "xi": xi1},
        {"captain": "P0", "vice_captain": "P1", "xi": list(reversed(xi1))},
        {"captain": "P2", "vice_captain": "P3", "xi": xi2},
        {"captain": "P0", "vice_captain": "P2", "xi": xi2},
    ]
    out = summarize_hero11_leaderboard_polars(rows)
    assert out["total_teams"] == 4
    assert out["unique_lineups"] == 3
    assert out["duplication_rate_pct"] == 25.0
    by_player = {p["player"]: p for p in out["players"]}
    assert by_player["P0"]["sel_pct"] == 100.0
    assert by_player["P0"]["c_pct"] == 75.0
    assert out["top_cvc_pairs"][0]["captain"] == "P0"
    assert out["top_cvc_pairs"][0]["vice_captain"] == "P1"
    assert out["top_cvc_pairs"][0]["count"] == 2
