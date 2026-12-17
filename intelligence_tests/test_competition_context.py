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


def test_ipl_context_preserves_observed_impact_and_fixture_matchups(tmp_path):
    from gl_engine.intelligence.competition_context import build_context, fixture_context_summary
    people={name:name.lower() for name in ("A1","A2","A3","B1","B2")}
    info={"match_type":"T20","gender":"male","overs":20,"balls_per_over":6,
          "event":{"name":"Indian Premier League"},"dates":["2025-04-01"],"venue":"Test Ground",
          "teams":["Alpha","Beta"],"registry":{"people":people},"players":{"Alpha":["A1","A2","A3"],"Beta":["B1","B2"]}}
    delivery={"batter":"A1","non_striker":"A2","bowler":"B1","runs":{"batter":4,"extras":0,"total":4},
              "replacements":{"match":[{"in":"A3","out":"A2","reason":"impact_player","team":"Alpha"}]}}
    doc={"meta":{"created":"2025-04-02"},"info":info,"innings":[{"team":"Alpha","overs":[{"over":0,"deliveries":[delivery]}]}]}
    path=tmp_path/"match.json"
    path.write_text(json.dumps(doc))
    r=build_context(path,competition="IPL",gender="male",match_format="T20",cutoff="2025-04-03")
    assert len(r["matches"])==1
    assert r["observed_impact_events"]==[{"match_id":"match","date":"2025-04-01","team":"Alpha","innings":1,"over":0,
                                        "delivery_index":0,"incoming_id":"a3","outgoing_id":"a2"}]
    sides={"A":[{"id":"a1"},{"id":"a2"}],"B":[{"id":"b1"},{"id":"b2"}]}
    summary=fixture_context_summary(r,sides,"Test Ground")
    assert summary["observed_impact_event_count"]==1
    assert summary["impact_activation_model_applied"] is False
    assert summary["matchups"]==[{"batter_id":"a1","bowler_id":"b1","phase":"POWERPLAY",
                                  "represented_deliveries":1,"outcomes":{"4":1}}]
    assert summary["venue"]["matches"]==1
    with pytest.raises(ValueError,match="No point-in-time"):
        build_context(path,competition="IPL",gender="male",match_format="T20",cutoff="2025-04-02")
    with pytest.raises(ValueError,match="No point-in-time"):
        build_context(path,competition="ILT20",gender="male",match_format="T20",cutoff="2025-04-03")
