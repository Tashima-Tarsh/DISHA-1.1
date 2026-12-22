"""Screenshot-intake -> ranked Top-5. Synthetic XI only (no real match claim)."""
import importlib.util
import pathlib

SPEC = importlib.util.spec_from_file_location(
    "dream11_post_toss", pathlib.Path(__file__).parents[1] / "scripts" / "dream11_post_toss.py"
)
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)


def _xi(team, wk, bat, ar, bowl):
    rows = []
    for role, names in (("WK", wk), ("BAT", bat), ("AR", ar), ("BOWL", bowl)):
        for n in names:
            rows.append({"name": n, "team": team, "role": role, "credits": 8.5,
                         "sel_pct": 50.0, "c_pct": 5.0, "vc_pct": 4.0,
                         "batting_order": 5, "expected_overs": 2.0 if role in ("AR", "BOWL") else 0.0})
    assert len(rows) == 11
    return rows


def intake():
    a = _xi("AAA", ["A WK1"], ["A BAT1", "A BAT2", "A BAT3", "A BAT4", "A BAT5"], ["A AR1", "A AR2"], ["A B1", "A B2", "A B3"])
    b = _xi("BBB", ["B WK1"], ["B BAT1", "B BAT2", "B BAT3", "B BAT4", "B BAT5"], ["B AR1", "B AR2"], ["B B1", "B B2", "B B3"])
    data = {
        "match": {"match_id": "synthetic-1", "home_team": "AAA", "away_team": "BBB",
                  "venue": "Synthetic Stadium", "toss_winner": "AAA", "toss_decision": "bat",
                  "league_type": "grand_league", "spots": 700000},
        "players": a + b,
    }
    # realistic screenshot spread: some differentials (<35% selected)
    for i, p in enumerate(data["players"]):
        p["sel_pct"] = 15.0 if i % 3 == 0 else 80.0
    return data


def test_template_and_spot_parsing():
    assert mod.TEMPLATE["players"]
    assert mod.parse_spots("7,00,000") == 700000
    assert mod.parse_spots(6) == 6
    # GL = Mega League alias: both must resolve to grand_league handling
    for alias in ("GL", "Mega League", "mega_league"):
        d = intake()
        d["match"]["league_type"] = alias
        assert mod.run_top5(d, num_teams=1)["league_type_effective"] == "grand_league"


def test_venue_pacer_pitch_lifts_bowlers():
    plain = intake()
    pacer = intake()
    pacer["match"]["venue_stats"] = {"pitch": "Good for Pacers", "avg_runs": 148}
    p_plain, _ = mod.build_players(plain)
    p_pacer, _ = mod.build_players(pacer)
    by = {p.name: p.projected_points for p in p_plain}
    for a, b in zip(p_plain, p_pacer):
        if a.role == "BOWL":
            assert b.projected_points > by[a.name]
        if a.role == "BAT" and a.team == "BBB":  # low avg drag, no toss lift
            assert b.projected_points < by[a.name]


def test_rejects_wrong_player_count():
    bad = intake()
    bad["players"] = bad["players"][:21]
    try:
        mod.run_top5(bad)
        assert False, "expected ValueError"
    except ValueError as e:
        assert "exactly 22" in str(e)


def test_top5_ranked_and_valid():
    result = mod.run_top5(intake(), num_teams=5)
    assert result["rank_one_claim"] is None
    assert result["teams_generated"] == 5
    pts = [l["projected_points"] for l in result["lineups"]]
    assert pts == sorted(pts, reverse=True)
    assert [l["rank"] for l in result["lineups"]] == [1, 2, 3, 4, 5]
    for l in result["lineups"]:
        assert len(l["players"]) == 11
        assert l["total_credits"] <= 100.0
        assert l["captain"]["id"] != l["vice_captain"]["id"]
        counts = {}
        for p in l["players"]:
            counts[p["team"]] = counts.get(p["team"], 0) + 1
        assert max(counts.values()) <= 7
    assert "Rank 1" in mod.render_md(result)


def test_exact_credit_band():
    d = intake()
    for p in d["players"]:
        p["credits"] = 7.5
    d["exact_credits"] = 82.5
    result = mod.run_top5(d, num_teams=1)
    assert result["lineups"][0]["total_credits"] == 82.5


def test_invalid_fixture_and_duplicate_players():
    import pytest
    for change in ("team", "toss", "duplicate"):
        d = intake()
        if change == "team":
            d["players"][0]["team"] = "CCC"
        elif change == "toss":
            d["match"]["toss_winner"] = "CCC"
        else:
            d["players"][1]["name"] = d["players"][0]["name"]
        with pytest.raises(ValueError):
            mod.run_top5(d, num_teams=1)
