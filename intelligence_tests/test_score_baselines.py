import pytest

from gl_engine.score_baselines import evaluate_score_baselines, innings_states


def document(day, winner="A"):
    return {"info": {"dates": [day], "match_type": "T20", "gender": "male", "overs": 20,
                      "teams": ["A", "B"], "outcome": {"winner": winner}},
            "innings": [{"team": "A", "overs": [{"over": over, "deliveries": [
                {"batter": "a", "non_striker": "b", "bowler": "c",
                 "runs": {"batter": 1, "extras": 0, "total": 1}} for _ in range(6)]} for over in range(20)]},
                       {"team": "B", "overs": []}]}


def test_states_use_pre_delivery_values_and_actual_final_total():
    states = innings_states({"m1": document("2024-01-01")})
    assert [(row["runs"], row["balls_bowled"], row["final_total"]) for row in states[:2]] == [(6, 6, 120), (12, 12, 120)]


def test_evaluation_separates_matches_and_chronology():
    states = innings_states({f"m{day}": document(f"2024-01-{day:02d}") for day in range(1, 7)})
    result = evaluate_score_baselines(states)
    assert result["same_match_split"] is False and result["calibrated"] is False
    assert result["baselines"]["CURRENT_RUN_RATE"]["observations"] > 0
    assert result["baselines"]["CURRENT_RUN_RATE"]["mae"] == 0
    with pytest.raises(ValueError, match="five"):
        evaluate_score_baselines(states[:2])
    with pytest.raises(ValueError, match="Duplicate"):
        innings_states([("m", document("2024-01-01")), ("m", document("2024-01-02"))])
