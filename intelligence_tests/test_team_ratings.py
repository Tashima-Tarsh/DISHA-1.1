import pytest

from gl_engine.team_ratings import evaluate_team_ratings


def documents(days=6):
    result = {}
    for day in range(1, days + 1):
        result[f"m{day}"] = {"info": {"dates": [f"2024-01-{day:02d}"], "match_type": "T20", "gender": "male",
                                        "teams": ["A", "B"], "outcome": {"winner": "A" if day % 2 else "B"}}}
    return result


def test_chronological_ratings_never_update_from_same_day_or_test_results():
    docs = documents()
    docs["m3-second"] = {"info": {"dates": ["2024-01-03"], "match_type": "T20", "gender": "male",
                                   "teams": ["A", "B"], "outcome": {"winner": "B"}}}
    same_day = evaluate_team_ratings(docs)
    same_day_rows = {row["match_id"]: row for row in same_day["matches"]}
    assert same_day_rows["m3"]["pre_match_ratings"] == same_day_rows["m3-second"]["pre_match_ratings"]
    assert evaluate_team_ratings(docs)["ratings"] == evaluate_team_ratings(dict(reversed(list(docs.items()))))["ratings"]
    docs.pop("m3-second")
    docs["same-day"] = {"info": {"dates": ["2024-01-03"], "match_type": "T20", "gender": "male",
                                  "teams": ["C", "D"], "outcome": {"winner": "C"}}}
    result = evaluate_team_ratings(docs)
    matches = {row["match_id"]: row for row in result["matches"]}
    assert matches["m3"]["pre_match_ratings"]["A"] < 1500.0
    assert matches["same-day"]["pre_match_ratings"] == {"C": 1500.0, "D": 1500.0}
    assert result["same_day_updates"] is False
    assert result["calibrated"] is False
    assert all(row["partition"] == "TEST" for row in result["matches"] if row["date"] >= result["split"])
    assert result["candidate"]["matches"] == result["incumbent_frequency"]["matches"]


def test_final_ratings_ignore_holdout_and_prior_probabilities_have_finite_metrics():
    first = evaluate_team_ratings(documents(6))
    later = documents(6)
    later["m6"]["info"]["outcome"]["winner"] = "A"
    second = evaluate_team_ratings(later)
    assert first["ratings"] == second["ratings"]
    assert first["candidate"]["log_loss"] >= 0 and first["candidate"]["brier"] >= 0


def test_scope_and_duplicates_fail_closed():
    with pytest.raises(ValueError, match="Duplicate"):
        evaluate_team_ratings([("x", documents()["m1"]), ("x", documents()["m1"])])
    with pytest.raises(ValueError, match="five"):
        evaluate_team_ratings(documents(2))
    with pytest.raises(ValueError, match="five"):
        evaluate_team_ratings(documents(), match_format="ODI")
