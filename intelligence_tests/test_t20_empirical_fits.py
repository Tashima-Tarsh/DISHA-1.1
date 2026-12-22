"""Empirical fits: venue/pitch, batting lifecycle, captain policy, form windows."""
import pytest
from gl_engine.intelligence.venue_conditions import fit_venue_profiles, load_documents, validate_venue_metadata
from gl_engine.intelligence.batting_lifecycle import fit_batting_lifecycle
from gl_engine.intelligence.captain_policy import fit_captain_policy, recommend_field
from gl_engine.intelligence.form_windows import form_windows


def _doc(venue, inn_runs):
    innings = []
    for total in inn_runs:
        overs = []
        balls_left = total
        for ov in range(20):
            dels = []
            for _ in range(6):
                r = 1 if balls_left > 0 else 0
                balls_left -= r
                dels.append({"batter": "b1", "bowler": f"bw{ov % 2}", "runs": {"batter": r, "extras": 0, "total": r}, "wickets": []})
            overs.append({"over": ov, "deliveries": dels})
        innings.append({"team": "X", "overs": overs})
    return {"info": {"venue": venue}, "innings": innings}


@pytest.fixture
def docs():
    return [_doc("Wankhede", [120, 115]) for _ in range(4)] + [_doc("Chepauk", [80, 75]) for _ in range(4)]


def test_venue_profiles_and_pitch(docs):
    r = fit_venue_profiles(docs)
    assert r["profiles"]["Wankhede"]["first_innings_runs"]["0.5"] == 120.0
    assert r["profiles"]["Wankhede"]["empirical_pitch_class"] == "FLAT_HIGHWAY"
    assert r["profiles"]["Chepauk"]["empirical_pitch_class"] == "DRY_TURNER"
    assert r["profiles"]["Wankhede"]["boundary_dimensions"] is None  # unknown, never invented
    assert validate_venue_metadata({"boundary_straight_m": 65})["boundary_straight_m"] == 65
    with pytest.raises(ValueError):
        validate_venue_metadata({"altitude_m": 5})


def test_batting_lifecycle_buckets(docs):
    r = fit_batting_lifecycle(docs)
    assert "1-5" in r["buckets"] and r["buckets"]["1-5"]["balls"] > 0
    assert 0 <= r["buckets"]["1-5"]["dismissal_rate_shrunk"] <= 1


def test_captain_policy_change_rates(docs):
    r = fit_captain_policy(docs)
    assert r["change_after_wicket_expensive"]  # tables exist (no wickets in fixture -> normal bucket)
    assert recommend_field(2)["posture"] == "attacking_new_batter"
    assert recommend_field(40)["posture"] == "defensive_settled_batter"
    assert recommend_field(None)["posture"] == "unknown_balls_faced"


def test_form_windows_leakage_safe():
    recs = [{"date": f"2025-0{m}-01", "player": "p1", "venue": "V", "opposition": "O", "fantasy_points": float(m * 10)} for m in range(1, 8)]
    recs.append({"date": "2026-01-01", "player": "p1", "venue": "V", "opposition": "O", "fantasy_points": 999})
    r = form_windows(recs, as_of_date="2025-08-01", player="p1", venue="V", opposition="O")
    assert r["n_prior_matches"] == 7 and r["career_mean"] == pytest.approx(40.0)
    assert r["last_5_mean"] == pytest.approx(50.0)


def test_load_real_ipl_archive_samples():
    docs = list(load_documents("data/cricsheet/ipl_json.zip"))
    assert len(docs) > 100
    prof = fit_venue_profiles(docs[:50])
    assert prof["venue_count"] >= 1
    cap = fit_captain_policy(docs[:50])
    assert cap["change_after_wicket_expensive"]


def test_workload_and_role_changes():
    from gl_engine.intelligence.captain_policy import fit_workload_effect
    from gl_engine.intelligence.form_windows import role_change_history
    docs = [_doc("V", [120])]
    w = fit_workload_effect(docs)
    assert w["1"]["legal_balls"] > 0
    recs = [{"date": "2025-01-01", "player": "p", "role": "BAT", "batting_position": 3},
            {"date": "2025-02-01", "player": "p", "role": "AR", "batting_position": 5},
            {"date": "2026-01-01", "player": "p", "role": "BOWL", "batting_position": 8}]
    r = role_change_history(recs, as_of_date="2025-06-01", player="p")
    assert r["n_role_changes"] == 1 and r["batting_position_changes"] == 1  # future change excluded
