import numpy as np
import pytest
from gl_engine.ball_simulator import BallByBallGenerativeSimulator
from gl_engine.official_scoring import score_official
from gl_engine.intelligence.pipeline import research_match
from gl_engine.intelligence.models import m23

def teams():
    a=[{"id":f"a{i}"} for i in range(11)]
    b=[{"id":f"b{i}"} for i in range(11)]
    return a,b

def test_scoring_delegates_to_dated_scorer():
    st={"runs":25,"balls":15,"fours":3,"sixes":1,"wickets":0,
        "overs":0,"conceded":0,"out":False}
    expected=score_official(match_format="T20",runs=25,balls_faced=15,fours=3,sixes=1)
    assert BallByBallGenerativeSimulator().compute_fantasy_points(st)==expected["total_points"]

def test_joint_research_pipeline():
    a,b=teams()
    calls=[]
    def delivery_model(**context):
        calls.append(context)
        return m23([0.]*9,[True]+[False]*8)
    result=research_match(a,b,delivery_model=delivery_model, bowling_attack_a=a[:5],
                          bowling_attack_b=b[:5], n_sims=3,
                          lower_thresholds={p["id"]:0 for p in a+b})
    assert result["samples"].shape==(3,22)
    assert result["covariance"].shape==(22,22)
    assert len(result["players"])==22
    assert result["joint_statistics"]["lower_thresholds"]=={p["id"]:0 for p in a+b}
    assert "both_below_probability" in result["joint_statistics"]["pairs"][0]
    assert result["status"]=="RESEARCH_UNCALIBRATED"
    assert result["delivery_model"]=="CALLER_SUPPLIED"
    assert len(calls)==720
    assert {c["bowler_id"] for c in calls}<={p["id"] for p in a[:5]+b[:5]}
    assert np.isfinite(result["samples"]).all()

def test_fail_closed_without_model():
    a,b=teams()
    with pytest.raises(ValueError):
        research_match(a,b,delivery_model=None,bowling_attack_a=a[:5],bowling_attack_b=b[:5])
