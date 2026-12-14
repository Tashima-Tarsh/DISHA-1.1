from datetime import date

import pytest

from gl_engine.intelligence.competition_evidence import build_competition_evidence


def test_no_pre_match_evidence_fails_closed(tmp_path):
    with pytest.raises(ValueError, match="No pre-match competition evidence"):
        build_competition_evidence(tmp_path, before=date(2025, 1, 1))


def test_future_matches_cannot_change_earlier_evidence(tmp_path):
    import json
    doc = {"info": {"gender": "male", "match_type": "T20", "dates": ["2024-01-01"], "registry": {"people": {"a": "a", "b": "b"}}, "teams": ["A", "B"], "players": {"A": ["a"], "B": ["b"]}},
           "innings": [{"team": "A", "overs": [{"over": 0, "deliveries": [{"batter": "a", "bowler": "b", "runs": {"batter": 4, "extras": 0, "total": 4}}]}]}]}

    (tmp_path / "m.json").write_text(json.dumps(doc))
    before = build_competition_evidence(tmp_path, before=date(2024, 1, 2))
    future = dict(doc)
    future["info"] = dict(doc["info"], dates=["2025-01-01"])
    (tmp_path / "future.json").write_text(json.dumps(future))
    after = build_competition_evidence(tmp_path, before=date(2024, 1, 2))
    assert before["players"]["a"]["batting"]["runs"] == after["players"]["a"]["batting"]["runs"] == 4
