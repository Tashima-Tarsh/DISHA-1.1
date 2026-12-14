import json

import pandas as pd
import pytest

from training.delivery_features import process_format


def match(identifier, date, runs, innings=1):
    players = {"A": ["a", "b"], "B": ["c", "d"]}
    return {"info": {"match_ids": [identifier], "dates": [date], "teams": ["A", "B"],
                    "players": players, "registry": {"people": {p: p for p in sum(players.values(), [])}},
                    "venue": "Test Ground", "toss": {"winner": "A", "decision": "bat"}},
            "innings": [{"team": team, "overs": [{"over": 0, "deliveries": [
                {"batter": "a" if team == "A" else "c", "non_striker": "b", "bowler": "c" if team == "A" else "a",
                 "runs": {"batter": run, "extras": 0, "total": run}} for run in runs]}]}
                       for team in (["A", "B"][:innings])]}


def test_venue_features_use_only_completed_matches(tmp_path, monkeypatch):
    source = tmp_path / "source"
    source.mkdir()
    for name, date, runs in (("m1", "2024-01-01", [4, 0]), ("m2", "2024-01-02", [6, 0])):
        (source / f"{name}.json").write_text(json.dumps(match(name, date, runs)))
    monkeypatch.setattr("training.delivery_features.FEATURE_DIR", tmp_path / "features")
    monkeypatch.setattr("training.delivery_features.MANIFEST_DIR", tmp_path / "manifests")
    import pandas as pd
    outputs = []
    write_parquet = pd.DataFrame.to_parquet
    def capture(frame, path, index=False):
        outputs.append(frame)
        write_parquet(frame, path, index=index)
    monkeypatch.setattr(pd.DataFrame, "to_parquet", capture)
    class Storage:
        def upload_file(self, *args):
            return None
    process_format("T20", "test", [source], "features/", storage=Storage())
    frame = outputs[0]
    assert (frame[frame.match_id == "m1"].venue_avg_runs_per_delivery == 0).all()
    assert (frame[frame.match_id == "m1"].venue_wicket_rate == 0).all()
    assert (frame[frame.match_id == "m2"].venue_avg_runs_per_delivery == 2).all()
    assert (frame[frame.match_id == "m2"].venue_wicket_rate == 0).all()
    # Mutating the target delivery of m2 cannot change its own pre-match features.
    changed = match("m2", "2024-01-02", [0, 0])
    (source / "m2.json").write_text(json.dumps(changed))
    outputs.clear()
    class Storage:
        def upload_file(self, *args):
            return None
    process_format("T20", "test", [source], "features/", storage=Storage())
    changed_second = outputs[0][outputs[0].match_id == "m2"]
    assert (changed_second.venue_avg_runs_per_delivery == 2).all()
    assert (changed_second.venue_wicket_rate == 0).all()


def generate(tmp_path, documents):
    source = tmp_path / "source"
    source.mkdir(exist_ok=True, parents=True)
    for item in documents:
        name, date, runs = item[:3]
        identifier = item[3] if len(item) > 3 else name
        path = source / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(match(identifier, date, runs)))
    outputs = []
    class Storage:
        def upload_file(self, *args):
            return None
    from training import delivery_features
    delivery_features.FEATURE_DIR = tmp_path / "features"
    delivery_features.MANIFEST_DIR = tmp_path / "manifests"
    write_parquet = pd.DataFrame.to_parquet
    def capture(frame, path, index=False):
        outputs.append(frame)
        write_parquet(frame, path, index=index)
    pd.DataFrame.to_parquet = capture
    try:
        process_format("T20", "test", [source], "features/", storage=Storage())
    finally:
        pd.DataFrame.to_parquet = write_parquet
    return outputs[0]


def test_same_date_and_wickets_are_not_current_match_history(tmp_path):
    wicket = match("m1", "2024-01-01", [0])
    wicket["innings"][0]["overs"][0]["deliveries"][0]["wickets"] = [{"player_out": "a", "kind": "bowled"}]
    (tmp_path / "source").mkdir()
    (tmp_path / "source" / "m1.json").write_text(json.dumps(wicket))
    frame = generate(tmp_path, [("m2", "2024-01-01", [6]), ("m3", "2024-01-02", [6])])
    assert (frame[frame.match_id == "m2"].venue_avg_runs_per_delivery == 0).all()
    assert (frame[frame.match_id == "m3"].venue_avg_runs_per_delivery == 3).all()
    assert (frame[frame.match_id == "m3"].venue_wicket_rate == 0.5).all()


def test_same_date_player_and_matchup_history_are_deferred(tmp_path):
    frame = generate(tmp_path, [("m1", "2024-01-01", [6]), ("m2", "2024-01-01", [4]), ("m3", "2024-01-02", [1])])
    for match_id in ("m1", "m2"):
        rows = frame[frame.match_id == match_id]
        assert (rows.bat_deliveries_faced == 0).all()
        assert (rows.bowl_deliveries_bowled == 0).all()
        assert (rows.matchup_matchup_deliveries == 0).all()
    later = frame[frame.match_id == "m3"]
    assert (later.bat_deliveries_faced > 0).all()
    assert (later.bowl_deliveries_bowled > 0).all()
    assert (later.matchup_matchup_deliveries > 0).all()


def test_duplicate_match_identity_fails_closed(tmp_path):
    with pytest.raises(ValueError, match="Duplicate match ID"):
        generate(tmp_path, [("0/match", "2024-01-01", [1], "same"), ("1/match", "2024-01-02", [2], "same")])
