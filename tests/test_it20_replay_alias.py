from gl_engine.format_rules import replay_rules, score_format
from gl_engine.historical_replay import replay_match


def test_it20_uses_t20_rules_and_scoring():
    info = {"match_type": "IT20", "balls_per_over": 6}
    assert replay_rules(info) == replay_rules({"match_type": "T20", "balls_per_over": 6})
    assert score_format(replay_rules(info)) == "T20"


def test_it20_replay_preserves_t20_observed_accounting():
    # Small synthetic regression fixture, not historical evidence.
    info = {"match_type": "IT20", "balls_per_over": 6, "teams": ["A", "B"],
            "players": {"A": ["A1", "A2"], "B": ["B1", "B2"]},
            "registry": {"people": {"A1": "a1", "A2": "a2", "B1": "b1", "B2": "b2"}}}
    doc = {"info": info, "innings": [
        {"team": "A", "overs": [{"over": 0, "deliveries": [
            {"batter": "A1", "non_striker": "A2", "bowler": "B1",
             "runs": {"batter": 1, "extras": 0, "total": 1}}]}]},
        {"team": "B", "overs": [{"over": 0, "deliveries": [
            {"batter": "B1", "non_striker": "B2", "bowler": "A1",
             "runs": {"batter": 2, "extras": 0, "total": 2}}]}]},
    ]}
    international = replay_match(doc)
    doc["info"]["match_type"] = "T20"
    domestic = replay_match(doc)
    assert international == domestic
    assert international["format"] == "T20"
    assert international["innings"][0]["runs"] == 1
    assert international["innings"][1]["runs"] == 2
