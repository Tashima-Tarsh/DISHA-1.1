import numpy as np

from gl_engine.intelligence.full_match_evaluation import winner_probabilities
from gl_engine.intelligence.full_match_research import observed_result


def document(first, second):
    return {"info": {"match_type": "T20", "overs": 20, "balls_per_over": 6,
                     "teams": ["A", "B"], "players": {"A": ["a", "b"], "B": ["c", "d"]},
                     "registry": {"people": {"a": "a", "b": "b", "c": "c", "d": "d"}},
                     "outcome": {"winner": "A"}},
            "innings": [{"team": "A", "overs": [{"over": 0, "deliveries": [{"batter": "a", "non_striker": "b", "bowler": "c", "runs": {"batter": first, "extras": 0, "total": first}}]}]},
                        {"team": "B", "overs": [{"over": 0, "deliveries": [{"batter": "c", "non_striker": "d", "bowler": "a", "runs": {"batter": second, "extras": 0, "total": second}}]}]}]}


def test_observed_chase_win_defence_and_tie_are_not_inverted():
    assert observed_result(document(160, 161), "chase")["winner"] == "B"
    assert observed_result(document(160, 120), "defend")["winner"] == "A"
    tied = document(160, 160)
    tied["info"]["outcome"] = {"winner": "A"}
    assert observed_result(tied, "tie")["winner"] == "TIE"
    super_over = document(160, 160)
    super_over["info"]["outcome"] = {"winner": "A", "result": "super_over"}
    assert observed_result(super_over, "super")["winner"] == "A"
    bowl_out = document(160, 160)
    bowl_out["info"]["outcome"] = {"winner": "A", "bowl_out": True}
    assert observed_result(bowl_out, "bowl-out")["winner"] == "TIE"

def test_simulated_winner_distribution_uses_same_labels():
    result = winner_probabilities({"winners": ["A", "B", "TIE"]})
    assert result == {"A": 2 / 6, "B": 2 / 6, "TIE": 2 / 6}
