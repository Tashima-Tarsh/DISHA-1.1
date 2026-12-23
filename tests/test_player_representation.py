import json

import pytest

from gl_engine.intelligence.player_representation import fit_player_registry, observations_from_matches


def row(player="p1", day="2025-01-01", match="m1", runs=20, balls=20,
        venue="V1", opposition="B", **changes):
    value = {
        "player_id": player, "date": day, "match_id": match,
        "team": "A", "opposition": opposition, "venue": venue,
        "runs": runs, "balls_faced": balls, "dismissals": 1,
        "fours": 2, "sixes": 0, "wickets": 0,
        "legal_balls_bowled": 0, "conceded": 0, "batting_entry": 3,
    }
    value.update(changes)
    return value


def test_six_components_cutoff_recent_form_and_exact_shrunk_rates():
    history = [row(day=f"2025-01-{day:02d}", match=f"m{day}", runs=day, balls=day, fours=0)
               for day in range(1, 7)]
    history.append(row(day="2025-01-20", match="future", runs=1000))
    registry = fit_player_registry(
        history, format_name="T20", as_of="2025-01-20", archive_sha256="a" * 64,
        styles={"p1": {"batting_hand": "L", "bowling_style": None, "source": "registry"}},
    )
    player = registry["players"]["p1"]
    assert player["coverage"] == {"matches": 6, "source": "OBSERVED_PRIOR_MATCHES"}
    assert player["recent_form"]["matches"] == 5
    # Every included match scores one run per ball, so both prior and observations are 1.0.
    assert player["recent_form"]["runs_per_ball"] == pytest.approx(1.0)
    assert player["recent_form"]["balls_faced"] == 20
    assert player["recent_form"]["runs"] == 20
    assert player["ability"]["runs_per_ball"] == pytest.approx(1.0)
    assert player["ability"]["boundary_rate"] == pytest.approx(0.0)
    assert player["technical_style"]["batting_hand"] == "L"
    assert player["tactical_opportunity"]["mean_batting_entry"] == 3
    assert player["venue_compatibility"]["V1"]["matches"] == 6
    assert player["opposition_matchup"]["B"]["matches"] == 6
    assert registry["eligible_observations"] == 6
    json.dumps(registry, allow_nan=False)


def test_other_formats_cannot_inflate_t20_boundary_or_ability():
    history = [row(runs=100, balls=100, fours=0, sixes=0)]
    t20 = fit_player_registry(history, format_name="T20", as_of="2025-02-01", archive_sha256="a" * 64)
    test = fit_player_registry(history, format_name="TEST", as_of="2025-02-01", archive_sha256="a" * 64)
    # Shared raw data is used independently; no Test-to-T20 transfer is inferred.
    assert t20["format"] == "T20" and test["format"] == "TEST"
    assert t20["players"]["p1"]["representation_id"] != test["players"]["p1"]["representation_id"]
    assert t20["players"]["p1"]["ability"]["boundary_rate"] == pytest.approx(0.0)
    assert fit_player_registry(history, format_name="IT20", as_of="2025-02-01", archive_sha256="a" * 64)["format"] == "T20"


def test_cold_start_has_zero_observations_and_explicit_population_provenance():
    history = [row(player="known", runs=40, balls=20)]
    registry = fit_player_registry(
        history, format_name="T20", as_of="2025-01-02", archive_sha256="a" * 64,
        styles={"unknown": {"batting_hand": "R", "source": "registry"}},
    )
    unknown = registry["players"]["unknown"]
    assert unknown["coverage"]["matches"] == 0
    assert unknown["coverage"]["source"] == "FORMAT_POPULATION_PRIOR_NO_PLAYER_OBSERVATIONS"
    assert unknown["ability"]["balls_faced"] == 0
    assert unknown["ability"]["runs_per_ball"] == 2.0
    assert unknown["venue_compatibility"] == {}
    assert unknown["opposition_matchup"] == {}
    assert registry["population_prior"]["source"] == "SHRUNK_FORMAT_POPULATION_PRIOR"


def test_registry_identity_changes_with_history_not_input_order():
    first = fit_player_registry([row(), row(player="p2", match="m2")], format_name="T20",
                                as_of="2025-02-01", archive_sha256="a" * 64)
    second = fit_player_registry([row(player="p2", match="m2"), row()], format_name="T20",
                                 as_of="2025-02-01", archive_sha256="a" * 64)
    assert first == second
    changed = fit_player_registry([row(runs=21), row(player="p2", match="m2")], format_name="T20",
                                  as_of="2025-02-01", archive_sha256="a" * 64)
    assert first["registry_id"] != changed["registry_id"]


def test_invalid_counts_duplicate_players_and_missing_source_are_rejected():
    with pytest.raises(ValueError, match="SHA-256"):
        fit_player_registry([], format_name="T20", as_of="2025-01-01", archive_sha256="bad")
    with pytest.raises(ValueError, match="Duplicate"):
        fit_player_registry([row(), row()], format_name="T20", as_of="2025-02-01", archive_sha256="a" * 64)
    with pytest.raises(ValueError, match="nonnegative integer"):
        fit_player_registry([row(runs=-1)], format_name="T20", as_of="2025-02-01", archive_sha256="a" * 64)
    with pytest.raises(ValueError, match="Unsupported"):
        fit_player_registry([], format_name="IPL", as_of="2025-01-01", archive_sha256="a" * 64)


def test_cricsheet_adapter_preserves_ids_legal_balls_and_opposition():
    match = {
        "match_id": "m-real",
        "info": {
            "match_type": "T20", "dates": ["2025-01-01"], "teams": ["A", "B"],
            "venue": "V", "overs": 20, "balls_per_over": 6,
            "registry": {"people": {"Alice": "a1", "Bob": "b1"}},
        },
        "innings": [{"team": "A", "overs": [{"over": 0, "deliveries": [
            {"batter": "Alice", "non_striker": "Alice", "bowler": "Bob",
             "runs": {"batter": 4, "extras": 0, "total": 4}},
            {"batter": "Alice", "non_striker": "Alice", "bowler": "Bob",
             "runs": {"batter": 0, "extras": 1, "total": 1}, "extras": {"wides": 1}},
            {"batter": "Alice", "non_striker": "Alice", "bowler": "Bob",
             "runs": {"batter": 0, "extras": 0, "total": 0},
             "wickets": [{"kind": "bowled", "player_out": "Alice"}]},
        ]}]}],
    }
    observations = observations_from_matches([match], format_name="T20")
    registry = fit_player_registry(observations, format_name="T20", as_of="2025-01-02", archive_sha256="a" * 64)
    assert registry["players"]["b1"]["tactical_opportunity"]["mean_batting_entry"] is None
    assert registry["players"]["b1"]["tactical_opportunity"]["mean_legal_balls_bowled"] == 2
    assert observations == [
        {"match_id": "m-real", "date": "2025-01-01", "player_id": "a1",
         "team": "A", "opposition": "B", "venue": "V", "batting_entry": 1,
         "runs": 4, "balls_faced": 2, "dismissals": 1, "fours": 1, "sixes": 0,
         "wickets": 0, "legal_balls_bowled": 0, "conceded": 0},
        {"match_id": "m-real", "date": "2025-01-01", "player_id": "b1",
         "team": "B", "opposition": "A", "venue": "V", "batting_entry": None,
         "runs": 0, "balls_faced": 0, "dismissals": 0, "fours": 0, "sixes": 0,
         "wickets": 1, "legal_balls_bowled": 2, "conceded": 5},
    ]
