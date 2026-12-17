from datetime import date
import hashlib
import json
import numpy as np
import pytest

from gl_engine.intelligence.competition_context import VERSION, read_context, opportunity_context


def context():
    return {"schema_version": VERSION, "gender": "male", "format": "T20",
            "competition": "ILT20", "cutoff": "2026-12-17",
            "available_through": "2026-12-10",
            "players": {"p1": {"positions": [10]+[0]*10, "bat_innings": 10,
                                "roster_innings": 10, "legal_balls": 120,
                                "bowling_innings": 8}}}


def test_context_hash_scope_and_cutoff(tmp_path):
    raw = json.dumps(context()).encode()
    p = tmp_path / "context.json"
    p.write_bytes(raw)
    sha = hashlib.sha256(raw).hexdigest()
    args = dict(expected_sha256=sha, fixture_date=date(2026,12,17),
                gender="male", match_format="T20", competition="ILT20")
    assert read_context(p, **args)["competition"] == "ILT20"
    for changes in ({"expected_sha256":"0"*64}, {"fixture_date":date(2026,12,9)},
                    {"gender":"female"}, {"match_format":"ODI"}):
        with pytest.raises(ValueError):
            read_context(p, **(args | changes))


def test_workload_shrinkage_and_unseen_player():
    logits = np.log(np.full((2,11), 1/11))
    weights = np.array([6., 4.])
    result, adjusted, counts = opportunity_context(context(), ["p1","unknown"], logits, weights)
    assert adjusted.tolist() == [9.,4.]
    assert counts[0]["competition_bowling_innings"] == 8
    assert counts[1]["competition_roster_innings"] == 0
    assert np.exp(result[0]).argmax() == 0
    np.testing.assert_allclose(result[1], logits[1])
    np.testing.assert_allclose(np.exp(result).sum(axis=1), [1.,1.])
