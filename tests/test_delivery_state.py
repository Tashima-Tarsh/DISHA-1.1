"""The complete delivery-state contract rejects leakage and ambiguous state."""
import json

import pytest

from gl_engine.intelligence.delivery_state import DeliveryState


def state(**changes):
    values = {
        "format": "T20", "competition": "BBL", "venue": "Adelaide Oval",
        "innings": 2, "over": 16, "ball": 3, "striker": "a0000001",
        "non_striker": "a0000002", "bowler": "b0000001",
        "batting_hand": "L", "bowling_style": "RHPace",
        "runs": 132, "wickets": 4, "balls_remaining": 22,
        "required_run_rate": 8.5, "batter_balls_faced": 24,
        "bowler_workload": 15, "partnership_runs": 31,
        "match_phase": "DEATH", "weather": None, "pitch_evidence": None,
        "pre_match_history": {"ability": {"a0000001": 1.25}},
    }
    values.update(changes)
    return DeliveryState(**values)


def test_complete_state_serializes_all_requested_fields_and_missing_flags():
    current = state()
    payload = current.to_dict()
    assert payload["non_striker"] == "a0000002"
    assert payload["batter_balls_faced"] == 24
    assert payload["partnership_runs"] == 31
    assert payload["missing_fields"] == ["pitch_evidence", "weather"]
    assert current.balls_per_over == 6
    assert current.fingerprint() == state().fingerprint()
    assert current.fingerprint() != state(runs=133).fingerprint()
    json.dumps(payload, allow_nan=False)


def test_hundred_uses_five_legal_balls_and_test_supports_four_innings():
    hundred = state(format="HUNDRED", over=18, ball=5, innings=1,
                    required_run_rate=None, balls_remaining=6,
                    bowler_workload=15)
    assert hundred.balls_per_over == 5
    test = state(format="TEST", innings=4, over=83, match_phase="MIDDLE",
                 required_run_rate=None, bowler_workload=16,
                 balls_remaining=22)
    assert test.balls_per_over == 6
    with pytest.raises(ValueError, match="innings"):
        state(format="T20", innings=3)
    with pytest.raises(ValueError, match="ball"):
        state(format="HUNDRED", ball=6)


def test_state_rejects_future_evidence_and_nonfinite_numbers():
    with pytest.raises(ValueError, match="after delivery"):
        state(weather={"source": "station", "observed_at": "2027-01-01T00:00:00Z"},
              observed_at="2026-12-23T10:00:00Z")
    with pytest.raises(ValueError, match="finite"):
        state(required_run_rate=float("nan"))
    with pytest.raises(ValueError, match="timezone"):
        state(weather={"source": "station", "observed_at": "2026-12-23"})


def test_state_does_not_silently_accept_impossible_player_or_score_state():
    with pytest.raises(ValueError, match="distinct"):
        state(non_striker="a0000001")
    with pytest.raises(ValueError, match="partnership"):
        state(partnership_runs=133)
    with pytest.raises(ValueError, match="phase"):
        state(match_phase="POWERPLAY")
    with pytest.raises(ValueError, match="workload"):
        state(bowler_workload=25)
