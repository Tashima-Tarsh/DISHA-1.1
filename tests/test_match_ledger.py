"""Deterministic structural tests; not empirical training or calibration."""
from copy import deepcopy
import numpy as np
import pytest
from gl_engine.ball_simulator import BallByBallGenerativeSimulator, OUTCOMES
from gl_engine.intelligence.match_ledger import audit_innings, verify_scorecard

def sides():
    return ([{"id":f"a{i}"} for i in range(11)], [{"id":f"b{i}"} for i in range(11)])

def model(**kwargs):
    return np.array([.28,.30,.08,.01,.14,.08,.08,.02,.01])

@pytest.mark.parametrize("fmt", ["T20", "ODI", "T10"])
def test_streamed_joint_ledgers_replay(fmt):
    a,b=sides()
    records=[]
    sim=BallByBallGenerativeSimulator(seed=17,delivery_model=model,match_format=fmt)
    result=sim.simulate_match_samples(a,b,n_sims=5,bowling_attack_a=a[:5],
                                      bowling_attack_b=b[:5],ledger_sink=records.append)
    assert result["delivery_ledgers_audited"]==5
    assert result["samples"].shape==(5,22)
    for i,record in enumerate(records):
        assert record["scenario_index"]==i
        assert record["fantasy_points"]==result["samples"][i].tolist()
        first,second=record["innings"]
        assert first["ledger_verified"] and second["ledger_verified"]
        assert second["target"]==first["runs"]+1
        assert first["deliveries"] and second["deliveries"]
        assert all("deliveries" not in t for t in result["traces"][i])
        replay=audit_innings(first["deliveries"],first["batting_order"],
                              [p["id"] for p in b[:5]],match_format=fmt)
        assert replay["runs"]==first["runs"]

def test_reduced_overs_replay_requires_matching_limit():
    a,b=sides()
    records=[]
    BallByBallGenerativeSimulator(seed=17,delivery_model=model).simulate_match_samples(
        a,b,n_sims=1,bowling_attack_a=a[:5],bowling_attack_b=b[:5],
        ledger_sink=records.append,overs_distribution={10:1})
    first,second=records[0]["innings"]
    assert first["ledger_verified"] and second["ledger_verified"]
    replay=audit_innings(first["deliveries"],first["batting_order"],
                          [p["id"] for p in b[:5]],match_format="T20",max_overs=10)
    assert replay["legal_balls"]<=60
    with pytest.raises(ValueError,match="prematurely|termination|quota"):
        audit_innings(first["deliveries"],first["batting_order"],
                      [p["id"] for p in b[:5]],match_format="T20",max_overs=5)
    with pytest.raises(ValueError,match="prematurely"):
        audit_innings(first["deliveries"],first["batting_order"],
                      [p["id"] for p in b[:5]],match_format="T20")


def test_detects_tampered_event_and_scorecard():
    a,b=sides()
    sim=BallByBallGenerativeSimulator(seed=17,delivery_model=model)
    trace={"deliveries":[],"bowling_overs":[],"dismissals":[]}
    card=sim.simulate_innings(a,b[:5],trace=trace)
    bat=[p["id"] for p in a];bowl=[p["id"] for p in b[:5]]
    ledger=trace["deliveries"]
    replay=audit_innings(ledger,bat,bowl,match_format="T20")
    assert verify_scorecard(replay,card)
    for field,value in [("runs_after",9999),("batter","unknown"),("non_striker","unknown"),("bowler","unknown"),("physical",99)]:
        corrupted=deepcopy(ledger);corrupted[0][field]=value
        with pytest.raises(ValueError):audit_innings(corrupted,bat,bowl,match_format="T20")
    with pytest.raises(ValueError):audit_innings(ledger[:-1],bat,bowl,match_format="T20")
    with pytest.raises(ValueError):audit_innings(ledger+[ledger[-1]],bat,bowl,match_format="T20")
    card[bat[0]]["runs"]+=1
    with pytest.raises(ValueError):verify_scorecard(replay,card)
