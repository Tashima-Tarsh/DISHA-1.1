"""Runtime contract tests: synthetic fixture is for unit testing, not training."""
import copy
from datetime import date
from types import SimpleNamespace
import numpy as np
import pytest
from gl_engine.intelligence.fixture_ensemble import FixtureEnsembleDelivery
from gl_engine.intelligence.delivery import OUTCOMES,WICKET

def sample():
    a=[f"a{i}" for i in range(11)]
    b=[f"b{i}" for i in range(11)]
    f=SimpleNamespace(match_id="unit-fixture",match_date=date(2026,12,22),format="T20",gender="male")
    digest="a"*64
    names=["mlp","gru","transformer","graph","xgboost","lightgbm","catboost"]
    pred={"fixture":{"match_id":f.match_id,"date":f.match_date.isoformat(),"format":"t20","gender":"male","teams":[a,b]},
          "data_end":"2026-12-10","manifest_sha256":digest,"classes":OUTCOMES,"weights":{n:1/7 for n in names},
          "missing_role_history":[],"predictions":[{"batter":x,"bowler":y,"innings":i,"phase":p,"probabilities":[1/9]*9}
              for i in (1,2) for aa,bb in ((a,b),(b,a)) for x in aa for y in bb for p in range(3)]}
    return pred,dict(fixture=f,team_a=a,team_b=b,manifest_sha256=digest)

def test_distribution_and_free_hit():
    pred,k=sample()
    m=FixtureEnsembleDelivery(pred,**k)
    m.prime_innings(k["team_a"],k["team_b"],venue=None,innings=1)
    p=m(batter_id="a0",bowler_id="b0",phase="POWERPLAY",innings=1)
    q=m(batter_id="a0",bowler_id="b0",phase="POWERPLAY",innings=1,free_hit=True)
    assert np.allclose(p,np.ones(9)/9)
    assert q[WICKET]==0 and np.isclose(q.sum(),1)

@pytest.mark.parametrize("change",["date","hash","missing","duplicate","weights","nonfinite","scope"])
def test_invalid_prediction_refused(change):
    pred,k=sample()
    if change=="date":pred["data_end"]="2026-12-22"
    elif change=="hash":pred["manifest_sha256"]="b"*64
    elif change=="missing":pred["predictions"].pop()
    elif change=="duplicate":pred["predictions"][-1]=pred["predictions"][0]
    elif change=="weights":pred["weights"]["gru"]=1
    elif change=="nonfinite":pred["predictions"][0]["probabilities"][0]=float("nan")
    else:pred["fixture"]["gender"]="female"
    with pytest.raises(ValueError):FixtureEnsembleDelivery(pred,**k)

def test_missing_role_history_refused():
    pred,k=sample()
    pred["missing_role_history"]=["bowl:b0"]
    m=FixtureEnsembleDelivery(pred,**k)
    with pytest.raises(ValueError,match="Unobserved"):m.require_coverage(k["team_a"],k["team_b"])
